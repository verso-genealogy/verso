"""The frame every page stands in: the head, the menu, the search field, the theme button, the footer — and the two
files a crawler reads.

Every link is relative to the page, so the site is served the same from a project's path on a host and
from a domain of its own. Nothing is fetched from another host.
"""
from __future__ import annotations

import html
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from verso.ru import REPOSITORY
from verso.ru.messages import t

E = html.escape
CSS = "assets/site.css"
PERSONS_CSS = "assets/persons.css"     # beside it on a site with pages of persons, and on no other
SEARCH_JS = "assets/search.js"
THEME_JS = "assets/theme.js"
ICON = "assets/icon.svg"   # Verso's icon, the tab's and the footer's: the App's drawing (verso-app: brand/verso-icon.svg)
# The directories the site keeps for itself: no page of prose may take one.
RESERVED = frozenset({"assets", "books", "cards", "years", "names", "patronymics", "persons", "search", "about"})


@dataclass(frozen=True)
class Context:
    title: str                        # the site's name: the settlement's
    lang: str
    repo_url: str | None = None
    site_url: str | None = None       # with its final slash
    revision: str | None = None
    summary: str | None = None
    license_name: str | None = None
    license_url: str | None = None
    prose: Sequence[tuple[str, str]] = ()      # the pages of prose: (path, title), the contents first
    persons: bool = False             # whether the site has pages of persons


def root(path: str) -> str:
    """From a page's directory (`books/x/1900/birth/`, `` for the front page) back to the site's root."""
    return "../" * path.count("/")


def address(site_url: str, path: str) -> str:
    """A page's whole address: its path percent-encoded, as a sitemap and a canonical link spell it (a page of
    names is named in Cyrillic)."""
    return site_url + quote(path)


# The head's id and the theme button's: no heading's, as GitHub's slug drops the dot (a prose page's «Top» is `top`).
TOP = "page.top"
THEME = "page.theme"


def page(title: str, body: str, *, ctx: Context, path: str, head: str = "", scripts: Iterable[str] = (),
         top: bool = True) -> str:
    """A whole page: `body` inside the frame, `path` its directory from the root; `top=False` leaves out the
    footer's way back to the head (a page with a `<base>`, where «#…» leads to the base)."""
    up = root(path)
    name = E(ctx.title)
    full = name if not title else f"{E(title)} — {name}"
    canonical = f'<link rel="canonical" href="{E(address(ctx.site_url, path))}">' if ctx.site_url else ""
    about = f'<a href="{up}{E(ctx.prose[0][0])}">{E(str(t("site.nav.about")))}</a>' if ctx.prose else ""
    persons = f'<a href="{up}persons/">{E(str(t("site.nav.persons")))}</a>' if ctx.persons else ""
    persons_css = f'<link rel="stylesheet" href="{up}{PERSONS_CSS}">\n' if ctx.persons else ""
    nav = (f'<a href="{up}years/">{E(str(t("site.nav.years")))}</a>'
           f'<a href="{up}books/">{E(str(t("site.nav.books")))}</a>'
           f'<a href="{up}names/">{E(str(t("site.nav.names")))}</a>{persons}{about}')
    search = (f'<form class="search" action="{up}search/" method="get" role="search">'
              f'<input type="search" name="q" aria-label="{E(str(t("site.search.label")))}" '
              f'placeholder="{E(str(t("site.search.placeholder")))}">'
              f'<button type="submit">{E(str(t("site.search.go")))}</button></form>')
    tail = "".join(f'<script src="{up}{E(src)}" defer></script>' for src in scripts)
    theme = _theme_button()
    return (f'<!doctype html>\n<html lang="{E(ctx.lang)}">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{full}</title>\n{head}<link rel="stylesheet" href="{up}{CSS}">\n{persons_css}'   # a <base> before the links it resolves
            f'<link rel="icon" href="{up}{ICON}" type="image/svg+xml">\n'
            f'<script src="{up}{THEME_JS}"></script>\n{canonical}</head>\n'
            f'<body>\n<header class="top" id="{TOP}"><a class="brand" href="{up or "./"}">{name}</a>'
            f'<nav aria-label="{E(str(t("site.nav.label")))}">{nav}</nav>{search}{theme}</header>\n<main>\n{body}\n</main>\n{_footer(ctx, up, top)}{tail}\n</body>\n</html>\n')


# The three marks of the theme button: the system's (half a disc), light (a sun), dark (a crescent).
_THEME_MARKS = (
    ("auto", '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/>'),
    ("light", '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8'
              'M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>'),
    ("dark", '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>'),
)


def _theme_button() -> str:
    """The bar's theme button: hidden until `theme.js` wires it, so a page without scripts shows no dead control.
    Each mode's label rides in a `data-` attribute; the script shows the one in force."""
    said = {"auto": t("site.theme.auto"), "light": t("site.theme.light"), "dark": t("site.theme.dark")}
    labels = "".join(f' data-{mode}="{E(str(said[mode]))}"' for mode, _ in _THEME_MARKS)
    marks = "".join(f'<svg class="i-{mode}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{body}</svg>'
                    for mode, body in _THEME_MARKS)
    return (f'<button type="button" class="theme" id="{THEME}" hidden data-mode="auto"{labels} '
            f'aria-label="{E(str(said["auto"]))}">{marks}</button>')


# GitHub's mark — Octicons `mark-github`, Copyright (c) 2025 GitHub Inc., MIT License; its full text is
# assets/LICENSE.octicons.txt, which every site carries, and NOTICE names it. Drawn in the text's colour (site.css).
_GITHUB_MARK = (
    "M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75"
    "-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67"
    "-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.0"
    "8 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33"
    "-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1"
    ".3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"
)
_GITHUB_HOSTS = frozenset({"github.com", "www.github.com"})


def _repo_mark(url: str) -> str:
    """GitHub's mark before the footer's link to the repository, where the link leads to github.com: a picture of
    the word beside it, so hidden from a screen reader."""
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:  # a malformed address bears no mark; its link is still written, escaped
        return ""
    if host.lower() not in _GITHUB_HOSTS:
        return ""
    return (f'<svg class="gh" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">'
            f'<path d="{_GITHUB_MARK}"/></svg>')


def _footer(ctx: Context, up: str, top: bool) -> str:
    """The legend, the line of links — the village's data and the page — and, apart from them, what made the site."""
    parts = [f'<p class="legend"><span class="w">{E(str(t("site.legend.written_word")))}</span> — '
             f'{E(str(t("site.legend.written")))}; <span class="d">{E(str(t("site.legend.derived_word")))}</span> — '
             f'{E(str(t("site.legend.derived")))}; <span class="badge">{E(str(t("site.unreviewed")))}</span> — '
             f'{E(str(t("site.legend.unreviewed")))}</p>']
    line: list[str] = []
    if ctx.license_name:
        name = E(ctx.license_name)
        line.append(str(t("site.footer.license")) + " " + (
            f'<a href="{E(ctx.license_url)}" rel="license noopener">{name}</a>' if ctx.license_url else name))
    if ctx.repo_url:
        line.append(f'<a href="{E(ctx.repo_url)}" rel="noopener">{_repo_mark(ctx.repo_url)}'
                    f'{E(str(t("site.footer.repo")))}</a>')
    if ctx.revision:
        line.append(E(str(t("site.footer.revision", revision=ctx.revision))))
    line.append(f'<a href="{up}search/">{E(str(t("site.nav.search")))}</a>')
    if top:                                                          # a long book's foot, back to its head
        line.append(f'<a href="#{TOP}">{E(str(t("site.footer.top")))}</a>')
    parts.append(f'<p class="links">{" · ".join(line)}</p>')
    logo = f'<img src="{up}{ICON}" alt="" width="16" height="16">'       # a picture of the word beside it
    verso = f'<a href="{REPOSITORY}" rel="noopener">{logo}<span>Verso</span></a>'
    made = E(str(t("site.footer.made", verso="\0"))).replace("\0", verso)     # the link stands where the language puts it
    parts.append(f'<p class="made">{made}</p>')
    return f'<footer class="bottom">{"".join(parts)}</footer>\n'


def robots(ctx: Context) -> str:
    sitemap = f"Sitemap: {ctx.site_url}sitemap.xml\n" if ctx.site_url else ""
    return f"User-agent: *\nAllow: /\n{sitemap}"


def sitemap(ctx: Context, paths: Iterable[str]) -> str:
    """Every page's address, in the order given; asked only of a site that knows its own."""
    assert ctx.site_url is not None
    urls = "".join(f"<url><loc>{E(address(ctx.site_url, path))}</loc></url>\n" for path in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
