"""The proofsheet page: one HTML file, its style, fonts and script inlined, nothing fetched.

`render_page(spec, images, quotes)` — `images` is keyed `q1`, `n1` (a note) and `q1.more1` (the first `more` of
q1); `quotes` by the fact (`quote_key`: its ids and its roles — two facts quoting one record for other roles
quote it otherwise), each a `Quote` per id in the fact's order. The page keeps the owner's answers in
`localStorage` and copies the R6 block (`page.js`'s `formatBlock`).

`letters` are letters the reader's keyboard has not (`Letter`): the page offers them under the free answer being typed
into. The core names none — they are the books', and the caller's; with none given the page has no such tile.
"""
from __future__ import annotations

import html
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib import resources

from verso.core.i18n import language
from verso.core.messages import t
from verso.core.proofsheet.look import fonts_css, theme_css
from verso.core.proofsheet.prose import inline, prose
from verso.core.proofsheet.spec import Fact, Option, Question, Spec

CSP = ("default-src 'none'; img-src 'self' file:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'")


@dataclass(frozen=True)
class Image:
    file: str  # "crops/q01-01-5ob.jpg"
    caption: str
    source: str  # remembered | row-guess | box | page | column | spread | file
    role: str | None
    collapsed: bool
    group: str | None


@dataclass(frozen=True)
class Quote:
    header: str
    lines: tuple[tuple[str, str], ...]  # (label, text), shown «label: text»


@dataclass(frozen=True)
class Letter:
    """A letter offered under a free answer: a click types it, or Alt (Option on a Mac) with the key that has the
    physical `code` (`KeyT`), which the page calls `key`. With neither it is a click's alone."""
    letter: str
    code: str | None = None
    key: str | None = None


# A fact's quotes are looked up by what the fact asks: the ids it quotes and the roles it keeps.
QuoteKey = tuple[tuple[str, ...], tuple[str, ...]]


def quote_key(fact: Fact) -> QuoteKey:
    """The key of `fact`'s quotes in `render_page`'s `quotes`."""
    return (tuple(fact.quote), tuple(fact.roles))


def _asset(name: str) -> str:
    return resources.files("verso.core.proofsheet").joinpath("assets", name).read_text(encoding="utf-8")


def _e(text: str) -> str:
    return html.escape(text, quote=True)


def _json_for_script(data: object) -> str:
    """JSON that can sit in a `<script>`: no `<`, `>`, `&`, U+2028, U+2029 left raw."""
    text = json.dumps(data, ensure_ascii=False)
    for ch in "<>&\u2028\u2029":
        text = text.replace(ch, f"\\u{ord(ch):04x}")
    return text


def _figure(img: Image) -> str:
    caption = inline(img.caption)
    if img.role:  # the frame's colour is never the only sign of which reading it holds
        said = t("proofsheet.page.role_current") if img.role == "current" else t("proofsheet.page.role_proposed")
        caption = f'<span class="badge">{_e(str(said))}</span> {caption}'
    if img.source == "row-guess":
        caption += f' <span class="badge warn">{_e(str(t("proofsheet.page.guessed")))}</span>'
    cls = f' class="{_e(img.role)}"' if img.role else ""
    return (f'<figure{cls}><img src="{_e(img.file)}" alt="{_e(img.caption)}" loading="lazy">'
            f"<figcaption>{caption}</figcaption></figure>")


def _shown(img: Image) -> str:
    """One image: a figure, or the figure behind its caption when `collapsed` (in a group too)."""
    if img.collapsed:
        return f"<details><summary>{inline(img.caption)}</summary>{_figure(img)}</details>"
    return _figure(img)


def _images(images: Sequence[Image]) -> str:
    """The figures in order; the images of one `group` share one flex row, put where the group first appears.
    A collapsed image is folded behind its caption alone or within its group."""
    out: list[str] = []
    done: set[str] = set()
    for img in images:
        if img.group is not None:
            if img.group in done:
                continue
            done.add(img.group)
            members = [i for i in images if i.group == img.group]
            out.append('<div class="row">' + "".join(_shown(i) for i in members) + "</div>")
        else:
            out.append(_shown(img))
    return "\n".join(out)


def _fact(fact: Fact, quotes: Mapping[QuoteKey, Sequence[Quote]]) -> str:
    if fact.text is not None:
        value = prose(fact.text)
    else:
        cells: list[str] = []
        found = quotes.get(quote_key(fact))
        for k, rid in enumerate(fact.quote):
            q = found[k] if found is not None and k < len(found) else None
            if q is None:
                cells.append(f"<div>{_e(rid)}</div>")
            else:
                body = "; ".join(f"{_e(a)}: {_e(b)}" for a, b in q.lines)
                cells.append(f"<div>{_e(q.header)}" + (f" — {body}" if body else "") + "</div>")
        value = "".join(cells)
    cls = f' class="{_e(fact.role)}"' if fact.role else ""
    return f"<tr{cls}><th>{_e(fact.label)}</th><td>{value}</td></tr>"


def _control(target: str, label: str | None, options: Sequence[Option], own: bool) -> str:
    rec = str(t("proofsheet.page.recommended"))
    name = _e(target)
    out = [f'<div class="answer" data-target="{name}">']
    if label:
        out.append(f'<div class="plabel">{prose(label)}</div>')
    for o in options:
        mark = f' <span class="badge">{_e(rec)}</span>' if o.recommended else ""
        out.append(f'<label><input type="radio" name="{name}" value="{_e(o.key)}"> <span>{inline(o.text)}</span>{mark}</label>')
    if own:
        out.append(f'<textarea data-own="{name}" rows="2" placeholder="{_e(str(t("proofsheet.page.own_placeholder")))}"></textarea>')
    out.append(f'<button type="button" class="clear" data-clear="{name}">{_e(str(t("proofsheet.page.clear")))}</button>')
    out.append("</div>")
    return "\n".join(out)


def _question(pos: int, q: Question, images: Mapping[str, Sequence[Image]],
              quotes: Mapping[QuoteKey, Sequence[Quote]]) -> str:
    out = [f'<section class="question" id="{_e(q.id)}">', f'<h2><span class="num">{pos}</span> {_e(q.title)}</h2>']
    if q.facts:
        out.append("<table class=\"facts\">" + "".join(_fact(f, quotes) for f in q.facts) + "</table>")
    if q.text:
        out.append(prose(q.text))
    out.append(_images(images.get(q.id, ())))
    for k, m in enumerate(q.more, 1):
        out.append(f'<details class="more"><summary>{inline(m.summary)}</summary>'
                   + (prose(m.text) if m.text else "") + _images(images.get(f"{q.id}.more{k}", ()))
                   + "</details>")
    if q.pro or q.con or q.none_found:
        out.append('<div class="args">')
    if q.pro:
        out.append(f'<div class="box pro"><b>{_e(str(t("proofsheet.page.pro")))}.</b> {prose(q.pro)}</div>')
    if q.con:
        out.append(f'<div class="box con"><b>{_e(str(t("proofsheet.page.con")))}.</b> {prose(q.con)}</div>')
    elif q.none_found:
        out.append(f'<div class="box none">{_e(str(t("proofsheet.page.none_found")))}</div>')
    if q.pro or q.con or q.none_found:
        out.append("</div>")
    out.append(f'<div class="decide" role="group" aria-label="{_e(str(t("proofsheet.page.ask")))}">'
               f'<div class="ask">{prose(q.ask)}</div>')
    if q.parts:
        for p in q.parts:
            out.append(_control(f"{q.id}.{p.key}", p.text, p.options, q.own))
    else:
        out.append(_control(q.id, None, q.options, q.own))
    out.append("</div></section>")
    return "\n".join(out)


def _meta(spec: Spec) -> str:
    said = [spec.date, spec.id, f"{t('proofsheet.page.rev')} {spec.rev}", f"{t('proofsheet.page.hash')} {spec.hash}"]
    if spec.case:
        said.append(f"{t('proofsheet.page.case')} {spec.case}")
    return '<p class="meta">' + "".join(f'<span class="badge">{_e(x)}</span>' for x in said) + "</p>"


def render_page(spec: Spec, images: Mapping[str, Sequence[Image]],
                quotes: Mapping[QuoteKey, Sequence[Quote]], letters: Sequence[Letter] = ()) -> str:
    ui = {"copied": str(t("proofsheet.page.copied", n="{n}")), "failed": str(t("proofsheet.page.failed"))}
    data: dict[str, object] = {"id": spec.id, "rev": spec.rev, "hash": spec.hash, "targets": list(spec.targets()), "ui": ui}
    if letters:
        data["letters"] = [{"letter": x.letter, "code": x.code, "key": x.key} for x in letters]
        ui |= {"letters": str(t("proofsheet.page.letters")), "capital": str(t("proofsheet.page.letters_capital")),
               "insert": str(t("proofsheet.page.letters_insert", ch="{ch}")),
               "insert_key": str(t("proofsheet.page.letters_insert_key", ch="{ch}", keys="{keys}"))}
    head = [f"<h1>{_e(spec.title)}</h1>",
            _meta(spec)]
    if spec.intro:
        head.append(prose(spec.intro))
    body = list(head)
    for i, n in enumerate(spec.notes, 1):
        body.append(f'<section class="note"><h2>{_e(n.title)}</h2>{prose(n.text)}{_images(images.get(f"n{i}", ()))}</section>')
    for i, q in enumerate(spec.questions, 1):
        body.append(_question(i, q, images, quotes))
    if spec.outro:
        body.append(f'<div class="outro">{prose(spec.outro)}</div>')
    return f"""<!DOCTYPE html>
<html lang="{_e(language())}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(spec.title)}</title>
<style>
{fonts_css()}
{theme_css()}
{_asset("page.css")}
</style>
</head>
<body>
{chr(10).join(body)}
<footer><button type="button" id="copy">{_e(str(t("proofsheet.page.copy")))}</button> <span id="status"></span>
<textarea id="fallback" readonly rows="8" hidden></textarea></footer>
<script type="application/json" id="proofsheet-data">{_json_for_script(data)}</script>
<script>
{_asset("page.js")}
</script>
</body>
</html>
"""


__all__ = ["CSP", "Image", "Letter", "Quote", "QuoteKey", "quote_key", "render_page"]
