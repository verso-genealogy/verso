"""The site's pages: the front page, a book with its records, the indexes of books, of years and of
names, the search page and its index.

Each function returns the page whole (`shell.page`). The pages of names list mentions — a persona of
a record — never persons: who is one person is the village's folds' to say, and their pages are
`person_pages`'.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from verso.core import i18n
from verso.ru.messages import t
from verso.ru.site import model, records, shell, urls
from verso.ru.site.model import Book, Mention, Site
from verso.ru.site.records import Ui
from verso.ru.site.shell import Context

E = html.escape
NAMES = "names"
PATRONYMICS = "patronymics"
NAMELESS = "-"          # the page of those written with neither a surname nor a patronymic
UNREAD = "unread"       # the index's last section: the readings not made out
SEARCH_LIMIT = 200


# ---------------------------------------------------------------- titles and counts

def kind_title(book: Book, ui: Ui) -> str:
    """«Рождения», «Ревизия», «Исповедная роспись», «Список избирателей», «Карточки: судимость»."""
    if book.is_cards:
        return str(t("site.book.cards", kind=ui.enum("external_source_kind", book.kind)))
    header = {"written": book.written, "derived": book.docs[0].get("derived") or {}}
    named = records.value(header, "document_type") or (
        records.value(header, "record_type") if book.set_kind == "census" else None)
    title = str(named[0]) if named else ui.label(f"ui.set.{book.set_kind}.plural")
    title = title[:1].upper() + title[1:]
    return str(t("site.book.civil", title=title)) if book.civil else title


def part_label(book: Book) -> str:
    """A book's part of its case as a reader reads it: «part-2» as «часть 2»; a Latin slug alone («zamanilovka») is
    no part but a file's name for its village, which the book names already — nothing; any other as written
    («стр-34-35», «Заманиловка», another case's shelfmark)."""
    part = book.part or ""
    if numbered := re.fullmatch(r"part-(\d+)", part):
        return str(t("site.book.part", number=numbered.group(1)))
    return "" if re.fullmatch(r"[A-Za-z]+(?:-[A-Za-z]+)*", part) else part


def book_title(book: Book, ui: Ui) -> str:
    """A book's name in a list and at its page's head: its kind, year and parish; its case where another book of
    them stands in another case («Браки 1783 — Маниловка, Д. 14»); and its part of the case where it is one
    («Исповедная роспись 1828 — Маниловка, стр-34-35»). Two books of a year never read alike."""
    year = f" {book.year}" if book.year is not None else ""
    case = ", " + str(t("site.book.case", case=book.shelf["case"])) if book.twin else ""
    part = f", {label}" if (label := part_label(book)) else ""
    return f"{kind_title(book, ui)}{year} — {book.village}{case}{part}"


def grouped(count: int) -> str:
    """A number as a page prints it: from five figures on, its thousands set apart by a no-break space
    («12 257», «1924») — the space the site's fonts draw (`site.number.group`)."""
    if abs(count) < 10_000:
        return str(count)
    return f"{count:,}".replace(",", str(t("site.number.group")))


def counted(message: object, count: int) -> str:
    """A catalog's counted phrase, rendered for `count` (its plural form), with the number grouped («12 257
    записей»)."""
    return str(message).replace(str(count), grouped(count), 1)


def _records(count: int) -> str:
    return counted(t("counted.records", count=count), count)


def _unreviewed(count: int) -> str:
    return f' <span class="badge">{E(counted(t("site.unreviewed_count", count=count), count))}</span>' if count else ""


# ---------------------------------------------------------------- a book

def _shelf(book: Book) -> str:
    return str(t("site.book.cards_source")) if book.is_cards else records.shelfmark({}, book)


def _defaults(book: Book, ui: Ui) -> str:
    fills = {fill["field"]: fill for fill in ui.schema["books"].get(book.set_kind, {}).get("fills", ())}
    parts: list[str] = []
    for key, found in (book.written.get("defaults") or {}).items():
        shown = found.get("text") if isinstance(found, Mapping) else found
        if shown and key in fills:
            parts.append(f"{E(ui.label(fills[key]['label']))} — {E(str(shown))}")
    return "; ".join(dict.fromkeys(parts))


def book(book_: Book, ui: Ui, ctx: Context, surnames: Mapping[tuple[str, int], str] | None = None,
         persons: Mapping[str, Mapping[int, str]] | None = None) -> str:
    """A book's page, its records drawn whole; `surnames` (`surname_links`) — the page of the index of names each
    persona's surname leads to; `persons` (`person_pages.chips`) — the link to a persona's own page, by the record and
    the persona's place in it."""
    up = shell.root(book_.path)
    linked: dict[str, dict[int, str]] = {}
    for (record, place), key in (surnames or {}).items():
        linked.setdefault(record, {})[place] = f"{up}{NAMES}/{key}/"
    facts = [E(_shelf(book_))]
    if not book_.is_cards:
        church = book_.church
        facts.append(E(str(t("site.book.parish", village=book_.village)) + (f", {church}" if church else "")))
        if defaults := _defaults(book_, ui):
            facts.append(E(str(t("site.book.defaults"))) + " " + defaults)
        if book_.civil:
            facts.append(E(str(t("site.book.civil_note"))))
    count = f"{E(_records(len(book_.entries)))}{_unreviewed(book_.unreviewed)}"
    # The leaves by number («225об» before «229об»), not as the records run: a civil register lists its boys, then
    # its girls, and a reading may go back to a leaf.
    leaves = sorted(dict.fromkeys(entry.leaf for entry in book_.entries if entry.leaf and entry.leaf != "?"),
                    key=_natural)
    toc = ""
    if len(leaves) > 1:
        first = {leaf: next(e for e in book_.entries if e.leaf == leaf) for leaf in leaves}
        toc = (f'<nav class="leaves"><span class="k">{E(str(t("site.book.leaves")))}:</span> '
               + " ".join(f'<a href="#{urls.fragment(first[leaf].anchor)}">{E(leaf)}</a>' for leaf in leaves)
               + "</nav>")
    crumbs = (f'<p class="crumbs"><a href="{up}books/">{E(str(t("site.nav.books")))}</a>'
              + (f' · <a href="{up}years/{book_.year}/">{book_.year}</a>' if book_.year is not None else "")
              + "</p>")
    body = (f'{crumbs}<h1>{E(book_title(book_, ui))}</h1><ul class="facts">'
            + "".join(f"<li>{fact}</li>" for fact in facts) + f"<li>{count}</li></ul>{toc}"
            + "".join(records.render(entry, book_, ui, linked.get(entry.id), (persons or {}).get(entry.id)) for entry in book_.entries))
    return shell.page(book_title(book_, ui), body, ctx=ctx, path=book_.path)


# ---------------------------------------------------------------- the indexes of books and of years

def _book_link(book_: Book, ui: Ui, up: str, text_: str | None = None) -> str:
    return f'<a href="{up}{E(book_.path)}">{E(text_ or book_title(book_, ui))}</a>'


def books_index(site: Site, ui: Ui, ctx: Context) -> str:
    """The books by archive, then fund and inventory, then case: what a researcher asks an archive for."""
    path = f"{urls.BOOKS}/"
    up = shell.root(path)
    groups: dict[tuple[str, str], list[Book]] = {}
    # Each heading's anchor, of the shelfmark and not of its words in the site's language: a link to a fund holds
    # whatever the catalog says.
    bases: dict[tuple[str, str], tuple[str, str]] = {}
    unknown = str(t("site.cite.unknown"))
    for book_ in site.books:
        shelf = book_.shelf
        archive_ = shelf["archive"].replace("?", "")
        if book_.is_cards:
            key, base = (str(t("site.book.cards_source")), ""), (urls.CARDS, "")
        elif not archive_:                          # no archive, no fund of it: one heading, said once
            key, base = (unknown, ""), (urls.UNKNOWN, "")
        elif any(part in ("", "?") for part in shelf.values()):
            key, base = (archive_, unknown), (_slug(archive_, "archive"), urls.UNKNOWN)
        else:
            key = (shelf["archive"], str(t("site.book.fund", fund=shelf["fund"], inventory=shelf["inventory"])))
            base = (_slug(shelf["archive"], "archive"), _slug(f"{shelf['fund']}-{shelf['inventory']}", "fund"))
        groups.setdefault(key, []).append(book_)
        bases[key] = base
    # Archive by archive, a fund's number as a number («ф. 47» before «ф. 1978»), the cards last.
    ordered = sorted(groups.items(), key=lambda kv: (kv[1][0].is_cards, kv[0][0], _natural(kv[0][1])))
    anchors = _anchors([(key, bases[key]) for key, _ in ordered])
    out = [f'<h1>{E(str(t("site.nav.books")))}</h1>']
    if len(ordered) > 1:
        out.append(_toc(ordered, anchors))
    archive = None
    for (name, fund), found in ordered:
        if name != archive:
            out.append(f'<h2 id="{anchors[name]}">{E(name)}</h2>')
            archive = name
        rows = "".join(
            f"<tr><td>{E(book_.shelf['case'] + (', ' + part_label(book_) if part_label(book_) else '')) if not book_.is_cards else ''}</td>"
            f"<td>{book_.year if book_.year is not None else ''}</td><td>{_book_link(book_, ui, up, kind_title(book_, ui))}</td>"
            f"<td>{E(book_.village)}</td><td class=\"n\">{grouped(len(book_.entries))}{_unreviewed(book_.unreviewed)}</td></tr>"
            for book_ in sorted(found, key=lambda b: (_natural(b.shelf["case"]), b.year or 0,
                                                      site.books.index(b))))
        head = "".join(f"<th>{E(str(label))}</th>" for label in (
            t("site.col.case"), t("site.col.year"), t("site.col.kind"), t("site.col.parish"), t("site.col.records")))
        out.append((f'<h3 id="{anchors[(name, fund)]}">{E(fund)}</h3>' if fund else "") +
                   f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>')
    return shell.page(str(t("site.nav.books")), "".join(out), ctx=ctx, path=path)


def _anchors(groups: Sequence[tuple[tuple[str, str], tuple[str, str]]]) -> dict[str | tuple[str, str], str]:
    """An anchor for each archive's heading and each fund's, Latin as the site's paths are (`#gato`,
    `#gato-1049-10`): each group's (archive, fund) and the bases of their anchors; a second of one spelling told
    apart by a number."""
    out: dict[str | tuple[str, str], str] = {}
    taken: set[str] = set()

    def claim(key: str | tuple[str, str], base: str) -> None:
        found, count = base, 1
        while found in taken:
            count += 1
            found = f"{base}-{count}"
        taken.add(found)
        out[key] = found

    for (name, _), (archive, _) in groups:
        if name not in out:
            claim(name, archive)
    for (name, fund), (_, base) in groups:
        if fund:
            claim((name, fund), f"{out[name]}-{base}")
    return out


def _slug(text_: str, otherwise: str) -> str:
    try:
        return urls.slug(text_)
    except urls.BadAddress:
        return otherwise


def _toc(ordered: Sequence[tuple[tuple[str, str], list[Book]]], anchors: Mapping[str | tuple[str, str], str]) -> str:
    """The page's contents at its top: each archive, its funds beside it."""
    funds: dict[str, list[str]] = {}
    for (name, fund), _ in ordered:
        funds.setdefault(name, [])
        if fund:
            funds[name].append(f'<a href="#{anchors[(name, fund)]}">{E(fund)}</a>')
    rows = "".join(f'<li><a class="archive" href="#{anchors[name]}">{E(name)}</a>{"".join(" " + each for each in found)}</li>'
                   for name, found in funds.items())
    return f'<nav class="toc" aria-label="{E(str(t("site.books.toc")))}"><ul>{rows}</ul></nav>'


def _natural(text_: str) -> list[Any]:
    return [(0, int(part)) if part.isdigit() else (1, part) for part in re.split(r"(\d+)", text_) if part]


def home_parish(site: Site) -> str:
    """The site's own parish: the one most of its books' records name — not the village's directory, which may
    be named otherwise (a village of a church's other village), nor a card's village, which is the corpus's."""
    named: Counter[str] = Counter()
    for b in site.books:
        if not b.is_cards:
            named[b.village] += len(b.entries)
    return named.most_common(1)[0][0] if named else site.village


def _year_labels(books: list[Book], home: set[str], ui: Ui) -> list[str]:
    """A year's books as its row names them: the kind; the village where it is another than the site's own
    parish («Исповедная роспись — Заманиловка») — and then every book's village, its own parish's too, so none
    reads as the others' («Ревизия — Маниловка, Ревизия — Заманиловка»); and the shelfmark, with its part, where
    two books of the year would still read alike («Рождения — 47-9-755, стр-9»)."""
    named = len({b.village for b in books}) > 1 or any(b.village not in home for b in books)
    said = [[b.village] if named else [] for b in books]
    first = [kind_title(b, ui) + "".join(f" — {q}" for q in q_) for b, q_ in zip(books, said, strict=True)]
    return [kind_title(b, ui) + " — " + ", ".join(
                [*q_, b.shelfmark, *([part] if (part := part_label(b) or b.part or "") and part not in q_ else [])])
            if first.count(label) > 1
            else label
            for b, q_, label in zip(books, said, first, strict=True)]


# The years' columns: the three kinds of a metric book each its own, the rest — divorces, households, the listed, a
# kind the library does not know — one column, «other»: rare beside them, and counted in different units.
YEAR_KINDS = ("birth", "marriage", "death")
OTHER = "other"


def _year_kind(book: Book) -> str:
    return book.kind if book.kind in YEAR_KINDS else OTHER


def _kind_label(kind: str) -> str:
    labels = {"birth": t("site.years.kind.birth"), "marriage": t("site.years.kind.marriage"),
              "death": t("site.years.kind.death"), OTHER: t("site.years.kind.other")}
    return str(labels[kind])


def _count(count: int) -> str:
    """A cell of the years' counts: the number grouped, nothing for none — a year with no deaths reads as an empty
    column, not as a row of zeros."""
    return grouped(count) if count else ""


def years_index(site: Site, ui: Ui, ctx: Context) -> str:
    """The years: each with its books, its records by kind — births, marriages, deaths, and every other kind in one
    column (`YEAR_KINDS`, `OTHER`), each where the dated books hold it, unless one column alone would repeat the
    total — the total, and, where a dated book holds a record not yet read against its scan, how many of the year's
    are not. A count is the records' (a household of a revision is one), as a book's page counts them; the columns
    sum to the total. The cards have no year and stand below the table."""
    path = "years/"
    up = shell.root(path)
    home = home_parish(site)
    dated = [b for b in site.books if b.year is not None]
    kinds = [kind for kind in (*YEAR_KINDS, OTHER) if any(_year_kind(b) == kind for b in dated)]
    if len(kinds) < 2:
        kinds = []                                   # one column would repeat the total
    unread = any(b.unreviewed for b in dated)
    rows: list[str] = []
    for year in site.years:
        found = [b for b in site.books if b.year == year]
        links = ", ".join(_book_link(b, ui, up, label) for b, label in zip(
            found, _year_labels(found, {home, site.village}, ui), strict=True))
        cells = "".join(f'<td class="n">{_count(sum(len(b.entries) for b in found if _year_kind(b) == kind))}</td>'
                        for kind in kinds)
        total = sum(len(b.entries) for b in found)
        tail_cell = f'<td class="n">{_count(sum(b.unreviewed for b in found))}</td>' if unread else ""
        rows.append(f'<tr><td><a href="{year}/">{year}</a></td><td>{links}</td>{cells}'
                    f'<td class="n">{grouped(total)}</td>{tail_cell}</tr>')
    undated = [b for b in site.books if b.year is None]
    tail = ""
    if undated:
        tail = (f'<h2>{E(str(t("site.years.undated")))}</h2><ul>'
                + "".join(f"<li>{_book_link(b, ui, up)}</li>" for b in undated) + "</ul>")
    head = "".join(f"<th>{E(str(label))}</th>" for label in (t("site.col.year"), t("site.nav.books"))) + "".join(
        f'<th class="n">{E(str(label))}</th>' for label in (       # over the numbers, aligned as they are
            *map(_kind_label, kinds), t("site.years.total"), *((t("site.unreviewed"),) if unread else ())))
    body = (f'<h1>{E(str(t("site.nav.years")))}</h1><div class="scroll"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>{tail}')
    return shell.page(str(t("site.nav.years")), body, ctx=ctx, path=path)


def year(year_: int, site: Site, ui: Ui, ctx: Context) -> str:
    path = f"years/{year_}/"
    up = shell.root(path)
    years = site.years
    place = years.index(year_)
    around = []
    if place:
        around.append(f'<a href="../{years[place - 1]}/">← {years[place - 1]}</a>')
    if place + 1 < len(years):
        around.append(f'<a href="../{years[place + 1]}/">{years[place + 1]} →</a>')
    items = "".join(
        f"<li>{_book_link(b, ui, up)} — {E(_shelf(b))} · "
        f"{E(_records(len(b.entries)))}{_unreviewed(b.unreviewed)}</li>"
        for b in site.books if b.year == year_)
    body = (f'<p class="crumbs"><a href="../">{E(str(t("site.nav.years")))}</a></p><h1>{year_}</h1>'
            f'<ul class="books">{items}</ul><p class="around">{" · ".join(around)}</p>')
    return shell.page(str(year_), body, ctx=ctx, path=path)


# ---------------------------------------------------------------- names

@dataclass(frozen=True)
class NamePage:
    key: str                              # the directory's name
    title: str                            # «Сидоров, Сидорова»
    mentions: tuple[Mention, ...]
    doubtful: frozenset[int] = frozenset()   # the places in `mentions` of a reading with «?» folded in here
    unread: bool = False                  # a reading not made out («Ал?», «Ака?риева»): the index's last section


def name_key(text_: str) -> str:
    return unicodedata.normalize("NFC", text_).lower().replace("ё", "е")  # i18n: content


def _directory(title: str) -> str:
    """A name as its page's directory: letters, digits and hyphens, no longer than a file system takes."""
    return re.sub(r"[^\w-]+", "-", title).strip("-")[:80] or NAMELESS


def fold_feminine(keys: Iterable[str]) -> dict[str, str]:
    """Each key's page: a feminine form stands with its masculine one where the corpus has both
    («Сидорова» with «Сидоров», «Выдуманская» with «Выдуманский»)."""
    known = set(keys)
    out: dict[str, str] = {}
    for key in known:
        base = key
        if key.endswith("ая"):  # i18n: content
            base = next((key[:-2] + end for end in ("ий", "ой", "ый") if key[:-2] + end in known), key)  # i18n: content
        elif key.endswith("а") and key[:-1] in known:  # i18n: content
            base = key[:-1]
        out[key] = base
    return out


def _name_pages(mentions: Iterable[tuple[str, Mention]]) -> list[NamePage]:
    """The pages of an index of names; each lists its mentions in the site's order — by year, book, record.

    A reading with a «?» at its end whose form without it is read surely in the same index («Алексеевна?» beside
    «Алексеевна») stands on that form's page, marked: the very spelling first, else as the search folds it («Ѳ» as
    «Ф», a final hard sign), else its masculine or feminine («Ионов?» beside «Ионова»). Any other with a «?» — a part
    of a name, a letter not made out, a name read surely nowhere in the index — has a page of its own in the
    index's last section (`unread`), its address the same whatever order the records come in."""
    entries = list(enumerate(mentions))
    keys = {name_key(name) for _, (name, _) in entries if "?" not in name}
    sure: dict[str, str] = {}                   # a surely read name folded as the search folds it: its key
    for key in sorted(keys):
        sure.setdefault(model.fold(key), key)
    by_key: dict[str, list[tuple[int, str, Mention, bool]]] = {}
    unread: dict[str, list[tuple[int, str, Mention, bool]]] = {}
    for place, (name, mention) in entries:
        if "?" not in name:
            by_key.setdefault(name_key(name), []).append((place, name, mention, False))
        elif (stem := name.rstrip("?").strip()) and "?" not in stem and (key := _sure_page(stem, keys, sure)):
            by_key.setdefault(key, []).append((place, key, mention, True))   # the page's own spelling: no new one
        else:
            unread.setdefault(name_key(name), []).append((place, name, mention, True))
    base = fold_feminine(by_key)
    grouped_: dict[str, list[tuple[int, str, Mention, bool]]] = {}
    for key in sorted(by_key):
        directory = _directory(base[key][:1].upper() + base[key][1:])
        grouped_.setdefault(directory, []).extend(by_key[key])    # two names one directory holds: one page
    pages: list[NamePage] = [_name_page(directory, grouped_[directory]) for directory in sorted(grouped_, key=name_key)]
    taken = {name_key(directory) for directory in grouped_} | {NAMELESS}   # as a file system without case sees them
    for key in sorted(unread, key=lambda each: (name_key(each.replace("?", "")), each)):
        written = unicodedata.normalize("NFC", min(unread[key])[1])   # as first written: «?Сидоров», not «?сидоров»
        directory = _directory(written)
        while name_key(directory) in taken:                             # «?Сидоров» beside a surely read «Сидоров»
            directory += "-"
        taken.add(name_key(directory))
        pages.append(replace(_name_page(directory, unread[key]), title=written, unread=True))
    return pages


def _sure_page(stem: str, keys: set[str], sure: dict[str, str]) -> str | None:
    """The key of the surely read name a doubtful reading's `stem` is: the very spelling, else as the search folds
    it, else its masculine or feminine form so folded — or None."""
    if (key := name_key(stem)) in keys:
        return key
    folded = model.fold(stem)
    kin = [folded, folded + "а"]  # i18n: content — the feminine of a masculine
    if folded.endswith("а"):  # i18n: content
        kin.append(folded[:-1])
    if folded.endswith("ая"):  # i18n: content
        kin += [folded[:-2] + end for end in ("ий", "ой", "ый")]  # i18n: content
    if folded.endswith(("ий", "ой", "ый")):  # i18n: content
        kin.append(folded[:-2] + "ая")  # i18n: content
    return next((sure[each] for each in kin if each in sure), None)


def _name_page(directory: str, found_: list[tuple[int, str, Mention, bool]]) -> NamePage:
    found = sorted(found_, key=lambda each: each[0])
    first = name_key(directory)
    spellings = sorted({name_key(name) for _, name, _, _ in found}, key=lambda each: (each != first, each))
    title = ", ".join(each[:1].upper() + each[1:] for each in spellings)
    return NamePage(directory, title, tuple(mention for _, _, mention, _ in found),
                    frozenset(n for n, (_, _, _, doubt) in enumerate(found) if doubt))


def surname_pages(site: Site) -> list[NamePage]:
    return _name_pages((m.surname, m) for m in site.mentions if m.surname)


def surname_links(found: Iterable[NamePage]) -> dict[tuple[str, int], str]:
    """The page of the index of surnames each mention stands on, by its record and its place among the record's
    `persons` — what a record's card links its surname to (`model.drawn_surname`). A mention indexed by a surname the
    card does not draw (a maiden name beside the surname written) has no link: it would say one name and open
    another."""
    out: dict[tuple[str, int], str] = {}
    for page_ in found:
        for mention in page_.mentions:
            persona = mention.persona
            drawn = model.drawn_surname(persona)
            forms = {each[0] for form_ in ("modern", "original") if (each := model.form(persona, "surname", form_))}
            if drawn is not None and (mention.surname == drawn[0] or mention.surname in forms):
                out[(mention.entry.id, mention.place)] = page_.key
    return out


def patronymic_pages(site: Site) -> list[NamePage]:
    """Those the source writes with no surname, by the patronymic in the book's form."""
    return _name_pages((m.patronymic, m) for m in site.mentions if not m.surname and m.patronymic)


def nameless(site: Site) -> tuple[Mention, ...]:
    found = [m for m in site.mentions if not m.surname and not m.patronymic]
    return tuple(sorted(found, key=lambda m: name_key(m.given or m.as_written)))


def shown(mention: Mention) -> str:
    """A mention as a link's text: its name as written, or that none was («(имя не записано)») — a link
    must say where it leads."""
    return mention.as_written or str(t("site.names.unnamed"))


def role_said(mention: Mention, ui: Ui, *, female: bool | None = None) -> str:
    """Who the persona is in its record, as a list of mentions says it, in small letters: a relative's kinship and
    whose («отец невесты», «сын умершей»), a member's place in the household, else the slot — a woman by a woman's
    word. `female` — what the records of one person say together; else the persona's own."""
    node, link = mention.entry.node, mention.persona.get("link") or {}
    code, role = str(node.get("kind")), mention.role
    kind = ui.kind(code)
    if female is None:
        female = records.woman(mention.persona)
    relation, ref = records.value(link, "relationship"), records.value(link, "relationship_ref")
    if relation is not None or role == "relative":
        kin = ui.enum("relationship", relation[0]) if relation is not None else str(
            t("site.persons.role.relative_female") if female else t("site.persons.role.relative"))
        if ref is not None:
            return str(t("site.persons.role.kin_of", kin=kin, of=records.whose(ref[0], node, kind, ui))).lower()
        if code == "death":
            dead = next((each for each in node["persons"] if each.get("role") == "deceased"), {})
            return str(t("site.persons.role.kin_of", kin=kin, of=t("site.persons.role.of_deceased_female")
                         if records.woman(dead) else t("site.persons.role.of_deceased"))).lower()
        return kin.lower()
    if (place := records.value(link, "role")) is not None:
        return str(t("site.persons.role.head_female")) if female and place[0] == "head" else ui.enum("census_role", place[0]).lower()
    if code == "external_record" and mention.entry.book_id.rsplit("/", 1)[-1] in ("wwi", "wwii"):
        return str(t("site.persons.role.soldier"))
    if role == "member":
        return str(t("site.persons.role.member"))
    if female and role == "deceased":
        return str(t("site.persons.role.deceased_female"))
    if female and role == "godparent":
        return str(t("site.persons.role.godparent_female"))
    if female and role == "witness":
        return str(t("site.persons.role.witness_death_female") if code == "death" else t("site.persons.role.witness_female"))
    if code == "listed_person":
        return str(t("site.persons.role.listed"))
    label = next((slot["label"] for slot in kind["slots"] if slot["role"] == role), None)
    return ui.label(label).lower() if label else role


def own_parishes(site: Site) -> frozenset[str]:
    """The parishes a list of mentions does not name: the site's own and its village."""
    return frozenset((home_parish(site), site.village))


def parish(book_: Book, own: Collection[str]) -> str:
    """The parish of a mention's book, on a line of its own under the record, where it is another than `own`."""
    return f' <span class="k parish">{E(book_.village)}</span>' if book_.village not in own else ""


def mention_table(rows: Iterable[Sequence[str]], *, aged: bool = False, attrs: str = "") -> str:
    """Mentions as every page lists them — a surname's, a person's, the search's —: the year, who in the record, as
    written, the age where the page tells it (`aged`), the record. A cell is markup."""
    heads = [t("site.col.year"), t("site.persons.col.role"), t("site.persons.col.written"),
             *([t("site.persons.col.age")] if aged else []), t("site.persons.col.record")]
    body = "".join("<tr>" + "".join(f'<td class="age">{cell}</td>' if aged and n == 3 else f"<td>{cell}</td>"
                                    for n, cell in enumerate(row)) + "</tr>" for row in rows)
    head = "".join(f"<th>{E(str(label))}</th>" for label in heads)
    return (f'<div class="scroll"{attrs}><table class="ment"><thead><tr>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _mention_rows(mentions: Sequence[Mention], site: Site, ui: Ui, up: str,
                  doubtful: frozenset[int] = frozenset()) -> str:
    books, own = {b.id: b for b in site.books}, own_parishes(site)
    rows: list[list[str]] = []
    for place, mention in enumerate(mentions):
        book_ = books[mention.entry.book_id]
        href = f"{up}{E(book_.path)}#{urls.fragment(mention.entry.anchor)}"
        modern = (f' <span class="modern d">{E(mention.modern)}</span>'
                  if mention.modern and model.fold(mention.modern) != model.fold(mention.as_written) else "")
        doubt = f' <span class="doubt" title="{E(str(t("site.names.doubtful")))}">?</span>' if place in doubtful else ""
        badge = f' <span class="badge">{E(str(t("site.unreviewed")))}</span>' if mention.entry.unreviewed else ""
        rows.append([str(book_.year) if book_.year is not None else "", E(role_said(mention, ui)),
                     f'<a href="{href}">{E(shown(mention))}</a>{doubt}{modern}',
                     f'<span title="{E(book_title(book_, ui))}">{E(records.entry_name(mention.entry, book_, ui))}</span>'
                     f"{badge}{parish(book_, own)}"])
    return mention_table(rows)


def name(page_: NamePage, section: str, site: Site, ui: Ui, ctx: Context) -> str:
    path = f"{section}/{page_.key}/"
    up = shell.root(path)
    back = t("site.nav.names") if section == NAMES else t("site.names.patronymics")
    body = (f'<p class="crumbs"><a href="../">{E(str(back))}</a></p><h1 class="who">{E(page_.title)}</h1>'
            f'<p class="k">{E(counted(t("site.names.mentions", count=len(page_.mentions)), len(page_.mentions)))}</p>'
            + _mention_rows(page_.mentions, site, ui, up, page_.doubtful))
    return shell.page(page_.title, body, ctx=ctx, path=path)


def _letters(pages_: Sequence[NamePage]) -> str:
    by_letter: dict[str, list[NamePage]] = {}
    for page_ in pages_:
        by_letter.setdefault(page_.title[:1].upper(), []).append(page_)
    unread = [page_ for page_ in pages_ if page_.unread]
    by_letter = {letter: [p for p in found if not p.unread] for letter, found in by_letter.items()}
    by_letter = {letter: found for letter, found in by_letter.items() if found}
    heads = [(letter, letter, found) for letter, found in by_letter.items()]
    if unread:
        heads.append((UNREAD, str(t("site.names.unread")), unread))
    jump = " ".join(f'<a href="#{E(anchor)}">{E(head)}</a>' for anchor, head, _ in heads)
    blocks = "".join(
        f'<h2 id="{E(anchor)}">{E(head)}</h2>'
        + (f'<p class="k">{E(str(t("site.names.unread_what")))}</p>' if anchor == UNREAD else "")
        + '<ul class="names">' + "".join(
            f'<li><a href="{E(page_.key)}/">{E(page_.title)}</a> <span class="n">{grouped(len(page_.mentions))}</span></li>'
            for page_ in found) + "</ul>"
        for anchor, head, found in heads)
    return f'<nav class="letters">{jump}</nav>{blocks}'


def names_index(site: Site, ctx: Context) -> str:
    path = f"{NAMES}/"
    surnames = surname_pages(site)
    others: list[str] = []
    if patronymic_pages(site):
        others.append(f'<a href="../{PATRONYMICS}/">{E(str(t("site.names.patronymics")))}</a>')
    if nameless(site):
        others.append(f'<a href="../{PATRONYMICS}/{NAMELESS}/">{E(str(t("site.names.nameless")))}</a>')
    also = f'<p>{E(str(t("site.names.also")))} {", ".join(others)}.</p>' if others else ""
    body = (f'<h1>{E(str(t("site.names.surnames")))}</h1><p class="k">{E(str(t("site.names.what")))}</p>{also}'
            + _letters(surnames))
    return shell.page(str(t("site.names.surnames")), body, ctx=ctx, path=path)


def patronymics_index(site: Site, ctx: Context) -> str:
    path = f"{PATRONYMICS}/"
    body = (f'<p class="crumbs"><a href="../{NAMES}/">{E(str(t("site.nav.names")))}</a></p>'
            f'<h1>{E(str(t("site.names.patronymics")))}</h1><p class="k">{E(str(t("site.names.patronymics_what")))}</p>'
            + _letters(patronymic_pages(site)))
    return shell.page(str(t("site.names.patronymics")), body, ctx=ctx, path=path)


def nameless_page(site: Site, ui: Ui, ctx: Context) -> str:
    path = f"{PATRONYMICS}/{NAMELESS}/"
    body = (f'<p class="crumbs"><a href="../../{NAMES}/">{E(str(t("site.nav.names")))}</a></p>'
            f'<h1>{E(str(t("site.names.nameless")))}</h1>' + _mention_rows(nameless(site), site, ui, shell.root(path)))
    return shell.page(str(t("site.names.nameless")), body, ctx=ctx, path=path)


# ---------------------------------------------------------------- search

# What a book is as the search narrows it, in the order its filter lists them.
SOURCES = ("metric", "civil", "census", "list", "cards")


def source(book: Book) -> str:
    """A book as the search's filter of sources names it: a metric book, a civil register (a book of divorces is
    one whatever its header says: the DSL writes no `civil` of it, and a church kept none), a revision or a list of
    souls (`census`), another list (a voters' one), the cards of an external catalog."""
    if book.is_cards:
        return "cards"
    if book.set_kind == "census":
        return "census"
    if book.set_kind == "name_list":
        return "list"
    return "civil" if book.civil or book.set_kind == "divorces" else "metric"


def _source_label(name: str) -> str:
    labels = {"metric": t("site.search.source_metric"), "civil": t("site.search.source_civil"),
              "census": t("site.search.source_census"), "list": t("site.search.source_list"),
              "cards": t("site.search.source_cards")}
    return str(labels[name])


def search_index(site: Site, ui: Ui) -> str:
    """`search/index.json`: the books — where each is, its name, and what the filters ask of it: its year (none
    for a book without one), its source, its parish —; the records that name anyone — the book, the anchor, the name
    (`records.entry_name`), and 1 where it is unread —; and, for each mention, what a query is compared with (the
    modern and the written forms folded), what is shown, its record and who the persona is in it."""
    place = {book_.id: n for n, book_ in enumerate(site.books)}
    entries: dict[str, int] = {}
    said: list[list[Any]] = []
    rows: list[list[Any]] = []
    for m in site.mentions:
        if m.entry.id not in entries:
            entries[m.entry.id] = len(said)
            at = place[m.entry.book_id]
            said.append([at, m.entry.anchor, records.entry_name(m.entry, site.books[at], ui), int(m.entry.unreviewed)])
        rows.append([model.fold(f"{m.modern} {m.as_written}"), shown(m),
                     m.modern if model.fold(m.modern) != model.fold(m.as_written) else "",
                     entries[m.entry.id], role_said(m, ui)])
    data = {"books": [[b.path, book_title(b, ui), b.year, source(b), b.village] for b in site.books],
            "records": said, "rows": rows}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"


def _counted_forms(lang: str) -> str:
    """How many mentions a search finds, in every plural form of the site's language, by the form's name (CLDR's, as
    a browser's `Intl.PluralRules` tells it): the script says the number."""
    forms: dict[str, str] = {}
    for count in range(1, 121):
        if (form := i18n.plural(lang, count)) not in forms:
            forms[form] = str(t("site.names.mentions", count=count)).replace(str(count), "{count}", 1)
    return json.dumps(forms, ensure_ascii=False)


def _choice(name: str, label: object, choices: Sequence[tuple[str, str]]) -> str:
    options = "".join(f'<option value="{E(value)}">{E(text_)}</option>' for value, text_ in choices)
    return (f'<label>{E(str(label))} <select name="{name}" id="{name}">'
            f'<option value="">{E(str(t("site.search.any")))}</option>{options}</select></label>')


def _filters(site: Site) -> str:
    """What narrows a search, of what the site holds: the years where it has more than one, the sources and the
    parishes where its books are of more than one, the records read against their scans where some are and some are
    not. Hidden until the script wires them: without it they would do nothing. The form does not hold a year outside
    the site's to its bounds (`novalidate`): a reader's 1800 is a bound like any other, not a search refused."""
    parts: list[str] = []
    years = site.years
    if len(years) > 1:
        bounds = f'min="{years[0]}" max="{years[-1]}" step="1" inputmode="numeric"'
        parts.append(f'<label>{E(str(t("site.search.year_from")))} <input type="number" name="from" id="from" '
                     f'{bounds} placeholder="{years[0]}"></label>'
                     f'<label>{E(str(t("site.search.year_to")))} <input type="number" name="to" id="to" '
                     f'aria-label="{E(str(t("site.search.year_to_whole")))}" {bounds} placeholder="{years[-1]}"></label>')
    sources = [name for name in SOURCES if any(source(book_) == name for book_ in site.books)]
    if len(sources) > 1:
        parts.append(_choice("source", t("site.search.source"), [(name, _source_label(name)) for name in sources]))
    villages = sorted({book_.village for book_ in site.books}, key=lambda each: (model.fold(each), each))
    if len(villages) > 1:
        parts.append(_choice("village", t("site.search.village"), [(each, each) for each in villages]))
    if 0 < site.unreviewed < site.records:
        parts.append(f'<label><input type="checkbox" name="reviewed" id="reviewed" value="1"> '
                     f'{E(str(t("site.search.reviewed")))}</label>')
    if not parts:
        return ""
    return f'<fieldset id="filters" class="filters" aria-label="{E(str(t("site.search.filters")))}" hidden>{"".join(parts)}</fieldset>'


def search(site: Site, ctx: Context) -> str:
    path = "search/"
    body = (f'<h1>{E(str(t("site.nav.search")))}</h1>'
            f'<form id="search" class="search wide" method="get" role="search" novalidate>'
            f'<input type="search" name="q" id="q" autofocus aria-label="{E(str(t("site.search.label")))}" '
            f'placeholder="{E(str(t("site.search.placeholder")))}">'
            f'<button type="submit">{E(str(t("site.search.go")))}</button>{_filters(site)}</form>'
            f'<p class="k">{E(str(t("site.search.hint")))}</p>'
            f'<noscript><p>{E(str(t("site.search.noscript")))} <a href="../{NAMES}/">{E(str(t("site.nav.names")))}</a>.</p></noscript>'
            f'<p id="status" role="status" data-loading="{E(str(t("site.search.loading")))}" '
            f'data-none="{E(str(t("site.search.none")))}" data-error="{E(str(t("site.search.error")))}" '
            f'data-mentions="{E(_counted_forms(ctx.lang))}" data-group="{E(str(t("site.number.group")))}" '
            f'data-of="{E(str(t("site.search.mentions_of", found="{found}", total="{total}")))}" '
            f'data-none-of="{E(str(t("site.search.none_of", total="{total}")))}" '
            f'data-more="{E(str(t("site.search.more", limit="{limit}")))}" '
            f'data-unread="{E(str(t("site.unreviewed")))}" data-own="{E(json.dumps(sorted(own_parishes(site)), ensure_ascii=False))}" data-limit="{SEARCH_LIMIT}"></p>'
            + mention_table((), attrs=' id="results" hidden'))
    return shell.page(str(t("site.nav.search")), body, ctx=ctx, path=path, scripts=(shell.SEARCH_JS,))


# ---------------------------------------------------------------- the front page and the missing one

def front(site: Site, ctx: Context) -> str:
    years = site.years
    span = f"{years[0]}–{years[-1]}" if len(years) > 1 else (str(years[0]) if years else "")
    stats = [counted(t("site.front.books", count=len(site.books)), len(site.books)), _records(site.records),
             counted(t("site.front.mentions", count=len(site.mentions)), len(site.mentions))]
    if span:
        stats.append(str(t("site.front.years", span=span)))
    listed = "".join(f"<li>{E(each)}</li>" for each in stats)
    if site.unreviewed:
        listed += f'<li>{E(counted(t("site.front.unreviewed", count=site.unreviewed), site.unreviewed))}</li>'
    ways = [("years/", t("site.nav.years"), t("site.front.by_years")),
            ("books/", t("site.nav.books"), t("site.front.by_books")),
            (f"{NAMES}/", t("site.nav.names"), t("site.front.by_names")),
            *(((f"{urls.PERSONS}/", t("site.nav.persons"), t("site.front.by_persons")),) if ctx.persons else ()),
            ("search/", t("site.nav.search"), t("site.front.by_search"))]
    # The card is its link whole, not its title alone: a reader aims at the tile, not at a word on it.
    cards = "".join(f'<li><a href="{href}"><span class="way">{E(str(title))}</span> <span>{E(str(what))}</span></a></li>'
                    for href, title, what in ways)
    prose = ""
    if ctx.prose:
        prose = (f'<h2>{E(str(t("site.nav.about")))}</h2><ul class="prose-list">'
                 + "".join(f'<li><a href="{E(path)}">{E(title)}</a></li>' for path, title in ctx.prose) + "</ul>")
    summary = f'<p class="summary">{E(ctx.summary)}</p>' if ctx.summary else ""
    cite = f'<h2>{E(str(t("site.front.cite_title")))}</h2><p>{E(str(t("site.front.cite")))}</p>'
    body = (f'<h1>{E(ctx.title)}</h1>{summary}<ul class="stats">{listed}</ul><ul class="ways">{cards}</ul>'
            f'{prose}<h2>{E(str(t("site.front.reading_title")))}</h2><p>{E(str(t("site.front.reading")))}</p>{cite}')
    return shell.page("", body, ctx=ctx, path="")


def not_found(ctx: Context) -> str:
    """`404.html`: the host serves it at any depth, so its links need the site's address (`<base>`)."""
    head = f'<base href="{E(ctx.site_url)}">\n' if ctx.site_url else ""
    body = (f'<h1>{E(str(t("site.not_found.title")))}</h1><p>{E(str(t("site.not_found.what")))}</p>'
            f'<p><a href="./">{E(ctx.title)}</a></p>')
    return shell.page(str(t("site.not_found.title")), body, ctx=ctx, path="", head=head, top=False)
