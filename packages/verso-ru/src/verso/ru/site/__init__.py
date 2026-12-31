"""A village's records as a static site (`verso site`): the books as the documents they are read
from, record by record, an index of the names and a search — plain files any host of static pages
serves, at any path.

`build` draws records v1 (`verso.core.records`), by the interface's schema (`ui-v1`), and, of a village that has them,
its person folds (`persons.json`, persons-v1) as the pages of persons. It runs no DSL file. The guide: `docs/site.md`.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass, replace
from importlib.resources import files as resources
from pathlib import Path
from typing import Any

from verso.core import i18n
from verso.core.records import ui as ui_schema
from verso.ru.messages import t
from verso.ru.site import check, model, pages, person_pages, prose, shell, urls
from verso.ru.site import people as people_
from verso.ru.site.errors import SiteError
from verso.ru.site.people import People, Settings
from verso.ru.site.records import Ui
from verso.ru.site.shell import RESERVED, Context

# The library's own files, under assets/: the stylesheet, the search, the theme, Verso's icon (the tab's and the footer's), the fonts
# the stylesheet draws with, each beside its licence (SIL OFL 1.1), and the licence of GitHub's mark in the footer
# (Octicons, MIT); NOTICE names the fonts and GitHub's mark (the icon is the App's own drawing).
FONTS = ("onest.woff2", "cormorant-garamond-italic.woff2", "jetbrains-mono.woff2", "noto-sans-old.woff2", "verso-headings.woff2",
         "OFL-Onest.txt", "OFL-CormorantGaramond.txt", "OFL-JetBrainsMono.txt", "OFL-NotoSans.txt", "OFL-PTSansNarrow.txt")
ASSETS = ("site.css", "search.js", "theme.js", "icon.svg", "LICENSE.octicons.txt", *(f"fonts/{name}" for name in FONTS))
# What a site with pages of persons takes besides: one without them is the bytes it was before there were any.
PERSONS_ASSETS = ("persons.css",)
__all__ = ["RESERVED", "BuildError", "Built", "Settings", "SiteError", "build"]


class BuildError(SiteError):
    """A site that cannot be built where it was asked."""


@dataclass(frozen=True)
class Built:
    out: Path
    pages: int
    bytes: int
    books: int
    records: int
    unreviewed: int
    problems: tuple[check.Problem, ...]
    persons: int = 0                       # the pages of persons
    hidden: int = 0                        # the folds with no page for the possibly living alone


def build(files: Iterable[Mapping[str, Any]], *, out: Path, village: str, title: str | None = None,
          lang: str | None = None, docs: Path | None = None, workspace: Path | None = None,
          repo_url: str | None = None, site_url: str | None = None, revision: str | None = None,
          summary: str | None = None, license_name: str | None = None, license_url: str | None = None,
          persons: Mapping[str, Any] | None = None, settings: Settings | None = None) -> Built:
    """The site of `files` — records-v1 file nodes of one village — written under `out`, which is new
    or empty. `persons`, the village's folds (persons-v1), and `settings`, the year of the publication, make the
    pages of persons: without either there are none, for the possibly living are told by that year. The same input makes the same bytes: nothing of the hour or the machine is written."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise BuildError(str(t("site.build.out_not_empty", out=out)))
    for address in (repo_url, site_url, license_url):
        if address and not address.startswith(("https://", "http://")):
            raise BuildError(str(t("site.build.bad_url", url=address)))
    if site_url and not site_url.endswith("/"):
        site_url += "/"
    nodes = list(files)
    with i18n.use(lang) if lang else nullcontext():
        site = model.load(nodes, village=village)
        people = people_.load(site, nodes, persons, settings) if persons is not None and settings is not None else None
        return _build(site, people, out, Context(
            title=title or village, lang=lang or i18n.language(), repo_url=repo_url, site_url=site_url,
            revision=revision, summary=summary, license_name=license_name, license_url=license_url), docs,
            workspace)


def _build(site: model.Site, people: People | None, out: Path, ctx: Context, docs: Path | None, workspace: Path | None) -> Built:
    ui = Ui(ui_schema.load_ui())
    prose_pages = prose.listed(docs)
    hidden = 0 if people is None else len(people.hidden)
    if people is not None and not people.pages and not people.settings.moved:
        people = None
    ctx = replace(ctx, persons=people is not None, prose=tuple((page.path, page.title) for page in prose_pages),
                  summary=ctx.summary or (prose.first_paragraph(docs) if prose_pages else None))
    written: dict[str, str] = {}
    taken: dict[str, str] = {}

    def page(path: str, text: str) -> None:
        """One page, at a path no other page has — nor would have where a file system tells no case apart."""
        key = path.casefold()
        if key in taken:
            raise BuildError(str(t("site.build.two_pages", first=taken[key] or "/", second=path or "/")))
        taken[key] = path
        written[path + check.INDEX] = text

    page("", pages.front(site, ctx))
    page("books/", pages.books_index(site, ui, ctx))
    page("years/", pages.years_index(site, ui, ctx))
    for year in site.years:
        page(f"years/{year}/", pages.year(year, site, ui, ctx))
    surnames = pages.surname_pages(site)
    links: dict[str, dict[tuple[str, int], str]] = {}             # by book: a page takes its own alone
    for (record, place), key in pages.surname_links(surnames).items():
        links.setdefault(urls.book_of(record), {})[(record, place)] = key
    mentions: dict[str, list[model.Mention]] = {}
    for mention in site.mentions:
        mentions.setdefault(mention.entry.book_id, []).append(mention)
    for book in site.books:
        chips = None if people is None else person_pages.chips(people, shell.root(book.path), mentions.get(book.id, ()))
        page(book.path, pages.book(book, ui, ctx, links.get(book.id), chips))
    page(f"{pages.NAMES}/", pages.names_index(site, ctx))
    for found in surnames:
        page(f"{pages.NAMES}/{found.key}/", pages.name(found, pages.NAMES, site, ui, ctx))
    patronymics = pages.patronymic_pages(site)
    if patronymics:
        page(f"{pages.PATRONYMICS}/", pages.patronymics_index(site, ctx))
        for found in patronymics:
            page(f"{pages.PATRONYMICS}/{found.key}/", pages.name(found, pages.PATRONYMICS, site, ui, ctx))
    if pages.nameless(site):
        page(f"{pages.PATRONYMICS}/{pages.NAMELESS}/", pages.nameless_page(site, ui, ctx))
    left: dict[str, str | None] = {}
    if people is not None:
        page(f"{urls.PERSONS}/", person_pages.index(people, ui, ctx))
        drawing = person_pages.Drawing(people, ui, ctx)
        for key, path in people_.addresses(people).items():
            page(path, drawing.page(key))
        left = people_.moved(people)
        for path, now in left.items():
            page(path, person_pages.moved_page(path, now, people, ui, ctx))
    page("search/", pages.search(site, ctx))
    for prose_page in prose_pages:
        assert docs is not None
        page(prose_page.path, prose.render(prose_page, docs, site, ctx, workspace or docs.parent.parent))
    listed = sorted(path.removesuffix(check.INDEX) for path in written)
    written["404.html"] = pages.not_found(ctx)
    written["search/index.json"] = pages.search_index(site, ui)
    written["robots.txt"] = shell.robots(ctx)
    if ctx.site_url:
        written["sitemap.xml"] = shell.sitemap(ctx, [path for path in listed if path not in left])
    total = 0
    for rel, text in written.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        data = text.encode("utf-8")
        target.write_bytes(data)
        total += len(data)
    assets = resources("verso.ru.site").joinpath("assets")
    (out / "assets").mkdir(parents=True, exist_ok=True)
    for name in (*ASSETS, *(PERSONS_ASSETS if people is not None else ())):
        data = assets.joinpath(*name.split("/")).read_bytes()
        (out / "assets" / name).parent.mkdir(parents=True, exist_ok=True)
        (out / "assets" / name).write_bytes(data)
        total += len(data)
    return Built(out, len(listed), total, len(site.books), site.records, site.unreviewed, tuple(check.verify(out)),
                 persons=0 if people is None else len(people.pages), hidden=hidden)
