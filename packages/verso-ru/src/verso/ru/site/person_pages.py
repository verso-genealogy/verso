"""The pages of persons: one of each person whose records the village's folds join (`verso.ru.site.people`), their
index by surname, and the pages left at an address a person's page has moved from.

A page is drawn of what the records say and, marked apart, of what the researcher adds in the fold; the fold's `#`
comments are never on it. A relative with a page of their own is a link to it, any other to the record that names
them. One possibly living is counted, not named.
"""
from __future__ import annotations

import html
import re
from calendar import Month
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Protocol
from urllib.parse import quote

from verso.ru.ages import format_age
from verso.ru.facts.model import BaptizedOn, BornOn, Bound, BuriedOn, Dated, DiedOn, DivorcedOn, FactDate, MarriedOn
from verso.ru.folds import vocabulary
from verso.ru.messages import t
from verso.ru.site import pages, records, shell, urls
from verso.ru.site.model import Mention
from verso.ru.site.people import About, Event, People
from verso.ru.site.prose import BRANCH
from verso.ru.site.records import Ui
from verso.ru.site.shell import Context

E = html.escape
_PLACES = 2                     # the residences a page's head names: the most written ones


class _Add(Protocol):
    """A row of a life, put in its place by its year, the order of its kind within it, and its day."""
    def __call__(self, order: int, year: int | None, label: object, when: str, what: str, *, derived: bool = False,
                 date: FactDate | None = None) -> None: ...


def _say(message: object) -> str:
    return E(str(message))


def _mentions(count: int) -> str:
    return E(pages.counted(t("site.names.mentions", count=count), count))


class Drawing:
    """The pages' drawer: the people, the schema and what every page asks of them."""

    def __init__(self, people: People, ui: Ui, ctx: Context) -> None:
        self.people = people
        self.ui = ui
        self.ctx = ctx
        self.up = shell.root(f"{urls.PERSONS}/x/")
        self.boundary = people.settings.boundary

    # ---------------------------------------------------------------- words

    def date(self, date: FactDate) -> str:
        """A fact's date as a card's (`records.date_object_text`)."""
        def month(number: int | None) -> str | None:
            return Month(number).name.lower() if number else None
        ranges = {Bound.BEFORE: "before", Bound.AFTER: "after", Bound.BETWEEN: "between"}
        return records.date_object_text({
            "day": date.day, "month": month(date.month), "year": date.year, "circa": date.circa,
            "day_end": date.end_day, "month_end": month(date.end_month), "year_end": date.end_year,
            "circa_end": date.end_circa, "date_range": ranges.get(date.bound) if date.bound else None}, self.ui)

    def name(self, key: str) -> str:
        """«Анна Петровна Сидорова (урожд. Иванова)»."""
        name = self.people.name(key)
        return name.text + (f' {t("site.persons.maiden", maiden=name.maiden)}' if name.maiden else "")

    def span(self, key: str) -> str:
        """The years of a life — «ок. 1826 — 1891», «род. 1850», «ум. 1850» —, else those of the mentions."""
        birth, death = self.people.birth(key), self.people.death(key)
        # A christening is some time after the birth, an age is in whole years: either gives it about.
        born = "" if birth is None else str(t("site.persons.circa", year=birth.year)) if isinstance(birth, About) \
            else self._year(birth.date, about=birth.kind is BaptizedOn)
        died = "" if death is None else self._year(death.date)
        if born and died:
            return f"{born} — {died}"
        if born:
            return str(t("site.persons.born", year=born))
        if died:
            return str(t("site.persons.died", year=died))
        years = self._years(key)
        return str(t("site.persons.mentioned", years=years)) if years else ""

    def _year(self, date: FactDate, *, about: bool = False) -> str:
        """The year of a date, with what bounds it."""
        if date.year is None:
            return ""
        if date.bound is not None:
            return self.date(FactDate(year=date.year, bound=date.bound, end_year=date.end_year))
        return str(t("site.persons.circa", year=date.year) if about or date.circa else date.year)

    def _years(self, key: str) -> str:
        years = self.people.years(key)
        return "" if not years else str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"

    def role(self, mention: Mention) -> str:
        """Who the person is in a record, a woman by a woman's word where the slot's is a man's."""
        code = str(mention.entry.node.get("kind"))
        if self.people.female(self.people.key_of(mention)):
            if mention.role == "deceased":
                return str(t("site.persons.role.deceased_female"))
            if mention.role == "godparent":
                return str(t("site.persons.role.godparent_female"))
        if code == "external_record" and mention.entry.book_id.rsplit("/", 1)[-1] in ("wwi", "wwii"):
            return str(t("site.persons.role.soldier"))
        return pages.role_label(mention, self.ui).lower()

    # ---------------------------------------------------------------- links

    def person(self, key: str, *, years: bool = True) -> str:
        """A relative: the link to their page, else to the record that names them."""
        paged = self.people.has_page(key)
        href = self.up + (urls.person_path(key) if paged else self._record(self.people.mentions(key)[0]))
        span = self.span(key) if years else ""
        return (f'<a class="{"person-link" if paged else "person-link one"}" href="{E(href)}">{E(self.name(key))}</a>'
                + (f' <span class="k n">{E(span)}</span>' if span else ""))

    def _record(self, mention: Mention) -> str:
        book = self.people.books[mention.entry.book_id]
        return f"{book.path}#{urls.fragment(mention.entry.anchor)}"

    def source(self, mention: Mention) -> str:
        """The record a line is of: «Рождения 1850, № 3», and that it is not yet read against its scan."""
        book, node = self.people.books[mention.entry.book_id], mention.entry.node
        year = f" {book.year}" if book.year is not None else ""
        number = records.value(node, "number") or records.value(node, "family_id")
        # The number stays on its sign's line.
        told = f", {records.entry_title(mention.entry, book, self.ui)}".replace("№ ", "№\u00a0") if number else ""
        badge = f' <span class="badge">{_say(t("site.unreviewed"))}</span>' if mention.entry.unreviewed else ""
        return (f'<a class="src" href="{self.up}{E(self._record(mention))}">'
                f"{E(pages.kind_title(book, self.ui))}{year}{E(told)}</a>{badge}")

    # ---------------------------------------------------------------- the head

    def head(self, key: str) -> str:
        people, mentions = self.people, self.people.mentions(key)
        years = self._years(key)
        chips = [E(self.span(key)) if people.birth(key) or people.death(key) else "",
                 _mentions(len(mentions)) + (f", {years}" if years else "")]
        places: Counter[str] = Counter()
        for mention in mentions:
            if (place := records.value(mention.persona, "residence")) is not None:
                places[str(place[0])] += 1
        chips.append(E(", ".join(place for place, _ in places.most_common(_PLACES))))
        if unread := sum(mention.entry.unreviewed for mention in mentions):
            chips.append(f'<span class="badge">'
                         f'{E(pages.counted(t("site.unreviewed_count", count=unread), unread))}</span>')
        written = dict.fromkeys(mention.as_written for mention in mentions if mention.as_written)
        forms = ", ".join(f'<span class="w">{E(form)}</span>' for form in written)
        return (f'<p class="crumbs"><a href="../">{_say(t("site.nav.persons"))}</a></p><h1>{E(self.name(key))}</h1>'
                f'<ul class="facts">{"".join(f"<li>{chip}</li>" for chip in chips if chip)}</ul>'
                + (f'<p class="forms"><span class="k">{_say(t("site.persons.forms"))}:</span> {forms}</p>' if forms
                   else "")
                + (f'<p class="forms"><span class="k">{_say(t("site.persons.added_name"))}:</span> '
                   f'<span class="d">{E(", ".join(added))}</span></p>' if (added := people.added_name(key)) else ""))

    # ---------------------------------------------------------------- a life

    def life(self, key: str) -> str:
        rows: list[tuple[tuple[int, int, tuple[int, int, int]], str]] = []

        def add(order: int, year: int | None, label: object, when: str, what: str, *, derived: bool = False,
                date: FactDate | None = None) -> None:
            mark = "d" if derived else "w"
            said = f'<span class="{mark} when">{E(when)}</span><span class="what">{what}</span>'
            day = date.earliest if date is not None else None
            # A day unknown stands after the days of its year known: a revision has none, a wedding of its year has.
            rows.append(((year or (9999 if order == 9 else 0), order, day or (0, 0, 0)), _row(label, f'<div class="who-c">{said}</div>')))

        self._birth(key, add)
        self._weddings(key, add)
        for mention in self.people.mentions(key):
            self._standing(mention, add)
        self._death(key, add)
        body = "".join(row for _, row in sorted(rows, key=lambda each: each[0]))
        for kind, label in ((vocabulary.Residence, t("site.persons.event.residence")),
                            (vocabulary.Occupation, t("site.persons.event.occupation"))):
            for said in dict.fromkeys(str(getattr(each, "place", None) or getattr(each, "text", ""))
                                      for each in self.people.told(key, kind)):
                body += _row(label, f'<div class="who-c"><span class="d when">{E(said)}</span>'
                                    f'<span class="what">{self._researcher()}</span></div>')
        return f'<div class="people life">{body}</div>' if body else ""

    @staticmethod
    def _researcher() -> str:
        return f'<span class="d">{_say(t("site.persons.researcher"))}</span>'

    def _event(self, event: Event, more: str = "") -> str:
        """Where an event is from: its record, or the researcher — with the place the fold gives it."""
        if event.mention is not None:
            return self.source(event.mention) + (f' <span class="k">— {E(more)}</span>' if more else "")
        place = f"{E(event.place)} · " if event.place else ""
        return place + self._researcher()

    def _birth(self, key: str, add: _Add) -> None:
        birth = self.people.birth(key)
        if isinstance(birth, About):
            why = t("site.persons.by_age", age=format_age(birth.age) or birth.age, year=birth.stated)
            add(0, birth.year, t("site.persons.event.birth"), str(t("site.date.circa", date=birth.year)),
                f'{self.source(birth.mention)} <span class="k">— {_say(why)}</span>', derived=True)
        elif birth is not None:
            label = t("site.persons.event.birth") if birth.kind is BornOn else t("site.persons.event.baptism")
            add(0, birth.year, label, self.date(birth.date), self._event(birth), derived=birth.mention is None,
                date=birth.date)
        drawn = [birth] if isinstance(birth, Event) else []
        self._loose(key, BornOn, 0, t("site.persons.event.birth"), drawn, add)
        # The christening of a birth's own record is said with it.
        self._beside_it(key, BaptizedOn, 0, t("site.persons.event.baptism"), drawn, add)
        self._told(key, BornOn, 0, t("site.persons.event.birth"), drawn, add)
        self._told(key, BaptizedOn, 0, t("site.persons.event.baptism"), drawn, add)

    def _loose(self, key: str, kind: type[Dated], order: int, label: object, drawn: list[Event], add: _Add) -> None:
        """The events records know within bounds, where no record gives the date itself."""
        if any(each.kind is kind and each.mention is not None and each.date.bound is None for each in drawn):
            return
        for each in self.people.loose(key, kind):
            if all(each.kind is not other.kind or each.date != other.date for other in drawn):
                add(order, each.year, label, self.date(each.date), self._event(each), date=each.date)
                drawn.append(each)

    def _beside_it(self, key: str, kind: type[Dated], order: int, label: object, drawn: list[Event], add: _Add) -> None:
        """The christening after the birth, the burial after the death: one of the same record is said with it."""
        if (event := self.people.event(key, kind)) is None or event in drawn:
            return
        if event.mention is None or all(each.mention is not event.mention for each in drawn):
            add(order, event.year, label, self.date(event.date), self._event(event), derived=event.mention is None,
                date=event.date)
        drawn.append(event)

    def _told(self, key: str, kind: type[Dated], order: int, label: object, drawn: Sequence[Event], add: _Add) -> None:
        """What the researcher says of an event besides the one `drawn`: another date, the place alone."""
        for date, place in dict.fromkeys(self.people.told_events(key, kind)):
            same = [each for each in drawn if each.kind is kind and (date is None or each.date == date)]
            if any(each.mention is None and each.place == place for each in same) or (same and not place) \
                    or (date is None and not place):
                continue
            year = date.year if date is not None else same[0].year if same else None
            add(order, year, label, "" if date is None else self.date(date),
                (f"{E(place)} · " if place else "") + self._researcher(), derived=True,
                date=date or (same[0].date if same else None))

    def _weddings(self, key: str, add: _Add) -> None:
        for kind, label in ((MarriedOn, t("site.persons.event.marriage")),
                            (DivorcedOn, t("site.persons.event.divorce"))):
            for event, other in self.people.weddings(key, kind):
                assert event.mention is not None
                spouse = "" if other is None else (self._unnamed() if self.people.living(other)
                                                   else self.person(other, years=False)) + " · "
                add(1, event.year, label, self.date(event.date), spouse + self.source(event.mention), date=event.date)

    def _standing(self, mention: Mention, add: _Add) -> None:
        """A record the person stands in without an event of the life: a household of a roll, a list, a card."""
        node = mention.entry.node
        kind = str(node.get("kind"))
        if kind not in ("household", "listed_person", "external_record"):
            return
        year = self.people.year(mention)
        age = format_age(self.people.age(mention)) or ""
        if kind == "external_record":
            written = records.value(node, "date")
            when = records.date_object_text(written[0], self.ui) if written is not None else ""
            told = [found[0] for path in ("rank", "casualty_reason") if (found := records.value(node, path)) is not None]
            label = self.ui.enum("external_source_kind", mention.entry.book_id.rsplit("/", 1)[-1])
        else:
            when, told = str(year or ""), [self.role(mention)] if kind == "household" else []
            label = pages.kind_title(self.people.books[mention.entry.book_id], self.ui)
        more = ", ".join(str(each) for each in (*told, age) if each)
        add(2, year, label, when, self.source(mention) + (f' <span class="k">— {E(more)}</span>' if more else ""))

    def _death(self, key: str, add: _Add) -> None:
        causes = E(", ".join(dict.fromkeys(str(each.text) for each in self.people.told(key, vocabulary.CauseOfDeath))))
        death = self.people.death(key)
        if death is not None:
            label = t("site.persons.event.burial") if death.kind is BuriedOn else t("site.persons.event.death")
            age = "" if death.mention is None else format_age(self.people.age(death.mention)) or ""
            cause = "" if not causes else f' <span class="d">· {causes}</span>' if death.mention is None else (
                f' <span class="d">· {causes}</span> · {self._researcher()}')
            add(9, death.year, label, self.date(death.date), self._event(death, age) + cause,
                derived=death.mention is None, date=death.date)
        drawn = [] if death is None else [death]
        self._loose(key, DiedOn, 9, t("site.persons.event.death"), drawn, add)
        self._beside_it(key, BuriedOn, 9, t("site.persons.event.burial"), drawn, add)
        self._told(key, DiedOn, 9, t("site.persons.event.death"), drawn, add)
        self._told(key, BuriedOn, 9, t("site.persons.event.burial"), drawn, add)
        if death is None and causes:
            add(9, None, t("site.persons.event.death"), "", f"{causes} · {self._researcher()}", derived=True)

    # ---------------------------------------------------------------- kin

    def _unnamed(self) -> str:
        return f'<span class="k">{_say(t("site.persons.hidden.name", year=self.boundary))}</span>'

    def _listed(self, keys: Sequence[str], *, children: bool = False, first: bool = False,
                years: Mapping[str, int | None] | None = None, note: object = "") -> str:
        """People as a list; the possibly living counted at its end, and what is to be said of them all."""
        shown = [key for key in keys if not self.people.living(key)]
        items = [f"<li>{self.person(key)}</li>" if years is None else
                 f'<li>{self.person(key, years=False)} <span class="k n">{years[key] or ""}</span></li>' for key in shown]
        if hidden := len(keys) - len(shown):
            items.append(f'<li class="k">{E(self._hidden(hidden, children, bool(shown)))}</li>')
        if note:
            items.append(f'<li class="k">{_say(note)}</li>')
        return f'<ul class="{"kids first" if first else "kids"}">{"".join(items)}</ul>' if items else ""

    def _hidden(self, count: int, children: bool, more: bool) -> str:
        said = (t("site.persons.hidden.children", count=count, year=self.boundary) if children
                else t("site.persons.hidden.people", count=count, year=self.boundary))
        return str(t("site.persons.hidden.more", what=said) if more else said)

    def _siblings(self, keys: Sequence[str]) -> str:
        women = [self.people.female(key) for key in keys]
        if len(keys) == 1:
            return str(t("site.persons.kin.sister") if women[0] else t("site.persons.kin.brother"))
        if all(women):
            return str(t("site.persons.kin.sisters"))
        return str(t("site.persons.kin.siblings") if any(women) else t("site.persons.kin.brothers"))

    def _one(self, group: Sequence[str]) -> str:
        """A parent or a spouse, one line for all alike: and how many of the mentions nobody joined."""
        if any(self.people.living(each) for each in group):
            return self._unnamed()
        if len(group) == 1:
            return self.person(group[0])
        loose = sum(len(self.people.mentions(each)) for each in group if each not in self.people.folds)
        said: object = t("site.persons.kin.unjoined", count=loose)
        if group[0] in self.people.folds:
            said = t("site.persons.hidden.more", what=said)
        return f'{self.person(group[0])} <span class="k">({_say(said)})</span>'

    def family(self, key: str) -> str:
        people = self.people
        rows: list[str] = []
        for women, label in ((False, t("site.persons.kin.father")), (True, t("site.persons.kin.mother"))):
            if groups := people.grouped([each for each in people.parents(key) if people.female(each) is women]):
                items = "".join(f"<li>{self._one(group)}</li>" for group in groups)
                rows.append(_row(label, f'<ul class="kids first">{items}</ul>'))
        for tie in people.siblings(key):
            who, mother = self._siblings(tie.keys), people.female(tie.parent)
            label = who if not tie.half else t("site.persons.kin.by_mother", who=who) if mother else (
                t("site.persons.kin.by_father", who=who))
            note = "" if tie.full or tie.half else t("site.persons.kin.one_mother") if mother else (
                t("site.persons.kin.one_father"))
            rows.append(_row(label, self._listed(tie.keys, first=True, note=note)))
        children = people.children(key)
        for group in people.grouped(people.spouses(key)):
            theirs = [child for child in children if not set(group).isdisjoint(people.parents(child))]
            children = [child for child in children if child not in theirs]
            label = (t("site.persons.kin.wife") if people.female(group[0]) or not people.female(key)
                     else t("site.persons.kin.husband"))
            rows.append(_row(label, f"<div>{self._one(group)}{self._listed(theirs, children=True)}</div>"))
        if children:
            rows.append(_row(t("site.persons.kin.children"), self._listed(children, children=True, first=True)))
        return f'<div class="people">{"".join(rows)}</div>' if rows else ""

    def around(self, key: str) -> str:
        people = self.people
        rows: list[str] = []
        for label, found in ((t("site.persons.kin.godparents"), people.godparents(key)),
                             (t("site.persons.kin.godchildren"), people.godchildren(key))):
            if found:
                years = {other: people.year(mention) for other, mention in found}
                rows.append(_row(label, self._listed([other for other, _ in found], first=True, years=years)))
        if vouched := people.vouched(key):
            items = "".join(f'<li>{self._couple(couple)} <span class="k n">{people.year(mention) or ""}</span></li>'
                            for couple, mention in vouched)
            rows.append(_row(t("site.persons.kin.surety"), f'<ul class="kids first">{items}</ul>'))
        return f'<div class="people">{"".join(rows)}</div>' if rows else ""

    def _couple(self, couple: Sequence[str]) -> str:
        said = [self._unnamed() if self.people.living(each) else self.person(each, years=False) for each in couple]
        if len(said) != 2:
            return ", ".join(said)
        return _say(t("site.persons.couple", first="\0", second="\1")).replace("\0", said[0]).replace("\1", said[1])

    # ---------------------------------------------------------------- every mention

    def _beside(self, mention: Mention) -> str:
        """Whose record it is, where it is not the person's own: the child christened, the couple wed, the dead."""
        found: dict[str, Mention] = {}
        for other in self.people.mentions_of_record(mention.entry.id):
            found.setdefault(other.role, other)

        def named(role: str) -> str:
            other = found[role]
            if self.people.living(self.people.key_of(other)):
                return str(t("site.persons.hidden.name", year=self.boundary))
            return other.as_written or str(t("site.names.unnamed"))
        kind = str(mention.entry.node.get("kind"))
        if kind in ("birth", "christening") and mention.role != "child" and "child" in found:
            return str(t("site.persons.beside.child", name=named("child")))
        if kind == "death" and mention.role != "deceased" and "deceased" in found:
            female = self.people.female(self.people.key_of(found["deceased"]))
            return str(t("site.persons.beside.died_female", name=named("deceased")) if female
                       else t("site.persons.beside.died", name=named("deceased")))
        for husband, wife in (("groom", "bride"), ("husband", "wife")):
            if husband in found and wife in found:
                if mention.role == husband:
                    return str(t("site.persons.beside.bride", name=named(wife)) if wife == "bride"
                               else t("site.persons.beside.wife", name=named(wife)))
                if mention.role == wife:
                    return str(t("site.persons.beside.groom", name=named(husband)) if husband == "groom"
                               else t("site.persons.beside.husband", name=named(husband)))
                return str(t("site.persons.couple", first=named(husband), second=named(wife)))
        return ""

    def table(self, key: str) -> str:
        rows: list[str] = []
        for mention in self.people.mentions(key):
            beside, role = self._beside(mention), self.role(mention)
            cells = [str(self.people.year(mention) or ""),
                     E(role[:1].upper() + role[1:]) + (f'<br><span class="k">{E(beside)}</span>' if beside else ""),
                     E(pages.shown(mention)), E(format_age(self.people.age(mention)) or ""), self.source(mention)]
            rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        head = "".join(f"<th>{_say(label)}</th>" for label in (
            t("site.col.year"), t("site.persons.col.role"), t("site.persons.col.written"), t("site.persons.col.age"),
            t("site.persons.col.record")))
        return (f'<div class="scroll"><table class="ment"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table></div>')

    def foot(self, key: str) -> str:
        """Who joined the records, the place in the village's data that says why, and the page's address."""
        site = self.people.folds[key].site
        why = ""
        if self.ctx.repo_url and site is not None:
            file = quote(f"{self.people.site.village}/{site.path}")
            href = f'{self.ctx.repo_url.rstrip("/")}/blob/{BRANCH}/{file}#L{site.line}'
            why = f' <a href="{E(href)}" rel="noopener">{_say(t("site.persons.fold.why"))}</a>'
        return (f'<footer class="cite"><span><span class="k">{_say(t("site.persons.fold.label"))}:</span> '
                f'{_say(t("site.persons.fold.joined"))}{why}</span> <code>{E(urls.person_path(key))}</code></footer>')

    def page(self, key: str) -> str:
        parts = [self.head(key)]
        for title, body in ((t("site.persons.life"), self.life(key)), (t("site.persons.family"), self.family(key)),
                            (t("site.persons.around"), self.around(key)), (t("site.persons.all"), self.table(key))):
            if body:
                parts.append(f"<h2>{_say(title)}</h2>{body}")
        return shell.page(self.name(key), "".join(parts) + self.foot(key), ctx=self.ctx, path=urls.person_path(key))


def _row(label: object, body: str) -> str:
    return f'<div class="p"><div class="role">{_say(label)}</div>{body}</div>'


# ---------------------------------------------------------------- the index, the moved, the links of the books

def index(people: People, ui: Ui, ctx: Context) -> str:
    """The persons by surname — a feminine form with its masculine, those of none last —, then by year of birth."""
    path = f"{urls.PERSONS}/"
    drawing = Drawing(people, ui, ctx)
    spelt: dict[str, Counter[str]] = {}
    for key in people.pages:
        if surname := people.name(key).surname:
            spelt.setdefault(pages.name_key(surname), Counter())[surname] += 1
    base = pages.fold_feminine([*spelt, *(pages.name_key(m.surname) for m in people.site.mentions if m.surname)])
    groups: dict[str, list[str]] = {}
    for key in people.pages:
        surname = people.name(key).surname
        groups.setdefault(base[pages.name_key(surname)] if surname else "", []).append(key)

    def title(group: str) -> str:
        if not group:
            return str(t("site.persons.no_surname"))
        return spelt[group].most_common(1)[0][0] if group in spelt else group[:1].upper() + group[1:]
    order = sorted(groups, key=lambda group: (not group, group))
    letters: dict[str, str] = {}
    anchors: set[str] = set()
    blocks: list[str] = []
    for place, group in enumerate(order):
        anchor = f"s{place + 1}" if not group else re.sub(r"[^\w-]+", "-", group)
        anchor = anchor if anchor not in anchors else f"{anchor}-{place + 1}"
        anchors.add(anchor)
        letters.setdefault(title(group) if not group else title(group)[:1], anchor)
        found = sorted(groups[group], key=lambda key: (
            people.birth_year(key) or next(iter(people.years(key)), 0), people.name(key).text, key))
        items = "".join(
            f'<li><a class="person-link" href="{E(urls.person_path(key).removeprefix(path))}">{E(drawing.name(key))}</a>'
            f'<span class="k n">{E(drawing.span(key))}</span>'
            f'<span class="k n">{_mentions(len(people.mentions(key)))}</span></li>' for key in found)
        blocks.append(f'<h2 id="{E(anchor)}">{E(title(group))}</h2><ul class="plist">{items}</ul>')
    jump = " ".join(f'<a href="#{urls.fragment(anchor)}">{E(letter)}</a>' for letter, anchor in letters.items())
    names = f'<a href="../{pages.NAMES}/">{_say(t("site.persons.index.names"))}</a>'
    what = _say(t("site.persons.index.what", count=pages.grouped(len(people.pages)), names="\0")).replace("\0", names)
    body = (f'<h1>{_say(t("site.nav.persons"))}</h1><p class="k">{what}</p>'
            f'<nav class="letters">{jump}</nav>{"".join(blocks)}')
    return shell.page(str(t("site.nav.persons")), body, ctx=ctx, path=path)


def moved_page(path: str, now: str | None, people: People, ui: Ui, ctx: Context) -> str:
    """What stands where a person's page was: the link to the page they have now, or that there is none."""
    drawing = Drawing(people, ui, ctx)
    if now is None:
        title = t("site.persons.moved.gone")
        link = f'<a href="../">{_say(t("site.persons.moved.index"))}</a>'
        text = _say(t("site.persons.moved.gone_what", index="\0")).replace("\0", link)
    else:
        title = t("site.persons.moved.title")
        text = _say(t("site.persons.moved.what", person="\0")).replace("\0", drawing.person(now))
    body = f'<p class="crumbs"><a href="../">{_say(t("site.nav.persons"))}</a></p><h1>{_say(title)}</h1><p>{text}</p>'
    return shell.page(str(title), body, ctx=ctx, path=path)


def chips(people: People, up: str, mentions: Iterable[Mention]) -> dict[str, dict[int, str]]:
    """The links a book's cards take to its people's pages, by the record and the persona's place in it: «7 упом.»."""
    out: dict[str, dict[int, str]] = {}
    for mention in mentions:
        key = people.key_of(mention)
        if not people.has_page(key):
            continue
        count = len(people.mentions(key))
        label = f'{people.name(key).text}: {pages.counted(t("site.names.mentions", count=count), count)}'
        out.setdefault(mention.entry.id, {})[mention.place] = (
            f'<a class="person" href="{up}{E(urls.person_path(key))}" title="{E(label)}">'
            f'{E(pages.counted(t("site.persons.chip", count=count), count))}</a>')
    return out
