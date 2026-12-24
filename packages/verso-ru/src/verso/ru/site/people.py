"""Who the mentions of a village are: its person folds (`persons.json`, schema persons-v1) over its records' mentions,
the lives and the kin the records give them, and the rule of the possibly living.

A person is a fold with its mentions among the records of the site; a mention no fold names is a person of its own, of
one record. A fold's mentions are taken as it writes them, a record not yet read against its scan too: the site shows
such records, marked. What the records assert — who was born, married and died when, who is whose parent — is the facts
layer's (`verso.ru.pipeline.facts`), read off the file nodes as the GEDCOM projection reads them
(`verso.ru.pipeline.replay`); no DSL file is run.

The possibly living: a person born in the boundary year or later — `LIVING_YEARS` before the year of the publication —
whose death neither a record nor the fold says has no page and is named on nobody's (`People.living`). The year is the
village's to write (`[site] published` of its village.toml), never the clock's: the same files make the same bytes.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, cast

from verso.core.folds import codec
from verso.core.folds.model import Mention as FoldMention
from verso.core.folds.model import Person as Fold
from verso.ru.ages import DAYS_PER_MONTH, age_bounds
from verso.ru.facts.model import (
    AgedYears, Assertion, AssertionSet, BaptizedOn, BornOn, Bound, BuriedOn, Dated, DiedOn, FactDate,
    GodparentOf, MarriedOn, NameClaim, ParentOf, SpouseOf, Stated, WitnessedAt)
from verso.ru.folds import vocabulary
from verso.ru.gender import Gender
from verso.ru.messages import t
from verso.ru.pipeline.facts import assertions_of
from verso.ru.pipeline.replay import Index, NodeIds
from verso.ru.site import model, urls
from verso.ru.site.errors import SiteError
from verso.ru.site.model import Mention, Node, Site

LIVING_YEARS = 110
MENTIONS = 2                    # a page is of a person with this many mentions or more

_BIRTH = (BornOn, BaptizedOn)
_DEATH = (DiedOn, BuriedOn)
# A fold's event of each kind of fact.
_EVENTS: Mapping[type[Dated], type] = {
    BornOn: vocabulary.Birth, BaptizedOn: vocabulary.Baptism, DiedOn: vocabulary.Death, BuriedOn: vocabulary.Burial}
_FORMS = ("given", "patronymic", "surname")


class FoldsRefused(SiteError):
    """A `persons.json` or records the pages of persons cannot be drawn from."""


@dataclass(frozen=True)
class Settings:
    """What the pages of persons are drawn by (`[site]` of the village's village.toml): the year of the publication,
    and the ids of the pages a published site had under another name."""
    published: int
    moved: Mapping[str, str] = field(default_factory=dict[str, str])

    @property
    def boundary(self) -> int:
        """The first year a birth in which leaves a person possibly living."""
        return self.published - LIVING_YEARS


@dataclass(frozen=True)
class Event:
    """A dated event of a life: `kind` the fact it is, `mention` the one that says it — None where the fold does, the
    researcher's word and no record's."""
    kind: type[Dated]
    date: FactDate
    mention: Mention | None
    place: str | None = None

    @property
    def year(self) -> int | None:
        return self.date.year


@dataclass(frozen=True)
class About:
    """A year of birth no record states, reckoned from the smallest age one gives."""
    year: int
    mention: Mention
    age: float | int | str
    stated: int                 # the year of that record


@dataclass(frozen=True)
class Name:
    given: str
    patronymic: str
    surname: str
    maiden: str

    @property
    def text(self) -> str:
        """«Анна Петровна Сидорова», or that no name was written."""
        return " ".join(part for part in (self.given, self.patronymic, self.surname) if part) or str(
            t("site.names.unnamed"))


class People:
    """The persons of a site and their kin. A person is named by a key: the fold's id, else the persona's own."""

    def __init__(self, site: Site, folds: Sequence[Fold], facts: Iterable[Assertion], settings: Settings) -> None:
        self.site = site
        self.settings = settings
        self.books = {book.id: book for book in site.books}
        self.folds: dict[str, Fold] = {fold.id: fold for fold in folds}
        self._of: dict[str, str] = {m.id: fold.id for fold in folds for m in fold.mentions
                                    if isinstance(m, FoldMention)}
        found: dict[str, list[Mention]] = {}
        for mention in site.mentions:                      # the site's order: by year, book and record
            found.setdefault(self.key(str(mention.persona["id"])), []).append(mention)
        self._mentions = {key: tuple(sorted(each, key=lambda m: self.year(m) or 0)) for key, each in found.items()}
        self._mention = {str(m.persona["id"]): m for m in site.mentions}
        self._records: dict[str, list[Mention]] = {}
        for mention in site.mentions:
            self._records.setdefault(mention.entry.id, []).append(mention)
        self._facts: dict[str, list[Assertion]] = {}
        self._parents: dict[str, dict[str, None]] = {}     # insertion-ordered sets: the records' order, not a hash's
        self._children: dict[str, dict[str, None]] = {}
        self._spouses: dict[str, dict[str, None]] = {}
        self._godparents: dict[str, dict[str, Mention]] = {}
        self._godchildren: dict[str, dict[str, Mention]] = {}
        self._vouched: dict[str, dict[str, dict[str, None]]] = {}
        self._wed: dict[str, str] = {}                      # a spouse of a record -> the other of the same record
        for fact in facts:
            self._read(fact)
        self._living: dict[str, bool] = {}
        self._names: dict[str, Name] = {}

    def _read(self, fact: Assertion) -> None:
        subject = self.key(fact.subject.id)
        self._facts.setdefault(subject, []).append(fact)
        if not isinstance(fact, ParentOf | SpouseOf | GodparentOf | WitnessedAt):
            return
        other = self.key(fact.other.id)
        if other == subject or subject not in self._mentions or other not in self._mentions:
            return                                          # one written for the kinship alone stands in no record
        match fact:
            case ParentOf():
                self._parents.setdefault(other, {})[subject] = None
                self._children.setdefault(subject, {})[other] = None
            case SpouseOf():
                self._spouses.setdefault(subject, {})[other] = None
                self._spouses.setdefault(other, {})[subject] = None
                self._wed.setdefault(fact.subject.id, other)
                self._wed.setdefault(fact.other.id, subject)
            case GodparentOf():
                if (here := self._mention.get(fact.subject.id)) is not None:
                    self._godparents.setdefault(other, {}).setdefault(subject, here)
                    self._godchildren.setdefault(subject, {}).setdefault(other, here)
            case WitnessedAt():
                self._vouched.setdefault(subject, {}).setdefault(fact.subject.id, {})[other] = None

    # ---------------------------------------------------------------- who

    def key(self, persona_id: str) -> str:
        return self._of.get(persona_id, persona_id)

    def key_of(self, mention: Mention) -> str:
        return self.key(str(mention.persona["id"]))

    def mentions(self, key: str) -> tuple[Mention, ...]:
        """A person's mentions, by year."""
        return self._mentions[key]

    def mentions_of_record(self, record_id: str) -> Sequence[Mention]:
        """Everyone a record names, in its order."""
        return self._records.get(record_id, ())

    def year(self, mention: Mention) -> int | None:
        """The year of a mention's record: its book's, a card's own date's."""
        book = self.books[mention.entry.book_id]
        if book.year is not None:
            return book.year
        date = (mention.entry.node.get("written") or {}).get("date") or {}
        return cast("int | None", date.get("year") if isinstance(date, Mapping) else None)

    def years(self, key: str) -> list[int]:
        return sorted({year for m in self.mentions(key) if (year := self.year(m)) is not None})

    @cached_property
    def pages(self) -> tuple[str, ...]:
        """Who has a page, by the fold's id: a fold of two mentions or more, not of one possibly living."""
        return tuple(sorted(key for key in self.folds
                            if len(self._mentions.get(key, ())) >= MENTIONS and not self.living(key)))

    @cached_property
    def hidden(self) -> tuple[str, ...]:
        """Who would have a page but may be living."""
        return tuple(sorted(key for key in self.folds
                            if len(self._mentions.get(key, ())) >= MENTIONS and self.living(key)))

    @cached_property
    def _paged(self) -> frozenset[str]:
        return frozenset(self.pages)

    def has_page(self, key: str) -> bool:
        return key in self._paged

    def name(self, key: str) -> Name:
        """The name a person goes by: the fold's `name=`, its `fixed=`, the modern form most of the records give —
        a reading in doubt only where there is no other —, its `known=`."""
        if key not in self._names:
            self._names[key] = self._name(key)
        return self._names[key]

    def _name(self, key: str) -> Name:
        pinned = [fact for mode in ("name", "fixed") for fact in self._said(key, mode, vocabulary.Name)]
        known = self._said(key, "known", vocabulary.Name)
        rejected = self._said(key, "reject", vocabulary.Name)

        def said(names: Iterable[vocabulary.Name], part: str) -> str:
            return next((str(value) for each in names if (value := getattr(each, part))), "")

        def recorded(part: str) -> str:
            forms: Counter[str] = Counter()
            for mention in self._mentions.get(key, ()):
                read = model.form(mention.persona, part, "modern") or (
                    model.form(mention.persona, "maiden_surname", "modern") if part == "surname" else None)
                if read is not None and any(char.isalnum() for char in read[0]) and not any(
                        getattr(each, part) == read[0] for each in rejected):
                    forms[read[0]] += 1
            sure = [(count, form) for form, count in forms.most_common() if "?" not in form]
            return (sure or [(0, form) for form, _ in forms.most_common()] or [(0, "")])[0][1]

        given, patronymic, surname = (said(pinned, part) or recorded(part) or said(known, part) for part in _FORMS)
        return Name(given, patronymic, surname, said(pinned, "maiden") or said(known, "maiden"))

    def gender(self, key: str) -> Gender | None:
        found = Counter(fact.gender for fact in self._facts.get(key, ()) if isinstance(fact, NameClaim) and fact.gender)
        return found.most_common(1)[0][0] if found else None

    def female(self, key: str) -> bool:
        return self.gender(key) is Gender.FEMALE

    # ---------------------------------------------------------------- what the fold says

    def _said[T](self, key: str, mode: str, kind: type[T]) -> list[T]:
        """The facts of a kind a fold writes in one of its modes, a group's (`Known`, `Reject`) taken apart."""
        fold = self.folds.get(key)
        if fold is None:
            return []
        value = fold.options.get(mode)
        written = value if isinstance(value, tuple) else () if value is None else (value,)
        facts = [each for group in cast("tuple[Any, ...]", written) for each in getattr(group, "facts", (group,))]
        return [each for each in facts if isinstance(each, kind)]

    def told(self, key: str, kind: type[Any]) -> list[Any]:
        """What the researcher says of a person beside the records: the facts of a kind, `fixed=` first."""
        return [*self._said(key, "fixed", kind), *self._said(key, "known", kind)]

    # ---------------------------------------------------------------- a life

    def events(self, key: str, kind: type[Dated]) -> list[Event]:
        """The events of a kind the records state of a person, a rejected date left out."""
        rejected: list[Any] = [each.date for each in self._said(key, "reject", _EVENTS[kind])] if kind in _EVENTS else []
        dates = [_fact_date(each) for each in rejected if each is not None]
        return [Event(kind, fact.date, mention) for fact in self._facts.get(key, ())
                if type(fact) is kind and isinstance(fact.basis, Stated)
                and fact.date.year is not None and fact.date not in dates
                and (mention := self._mention.get(fact.subject.id)) is not None]

    def event(self, key: str, kind: type[Dated]) -> Event | None:
        """The one event of a kind that happens once: what the fold fixes, else the fullest date of the records — of
        two alike the earlier —, else what the fold adds to them."""
        fixed, known = (self._folded(key, mode, kind) for mode in ("fixed", "known"))
        recorded = sorted((e for e in self.events(key, kind) if e.date.bound is None),
                          key=lambda e: (e.date.circa, e.date.month is None, e.date.day is None, e.date.earliest or ()))
        return next(iter([*fixed, *recorded, *known]), None)

    def _folded(self, key: str, mode: str, kind: type[Dated]) -> list[Event]:
        return [Event(kind, _fact_date(each.date), None, each.place)
                for each in cast("list[Any]", self._said(key, mode, _EVENTS[kind])) if each.date is not None]

    def birth(self, key: str) -> Event | About | None:
        """A person's birth, else the christening, else the year their smallest recorded age gives."""
        for kind in _BIRTH:
            if (found := self.event(key, kind)) is not None and found.year is not None and found.date.bound is None:
                return found
        ages: list[tuple[float, int, About]] = []
        for fact in self._facts.get(key, ()):
            if isinstance(fact, AgedYears) and isinstance(fact.basis, Stated) and fact.age is not None \
                    and (year := fact.as_of.year) is not None and (bounds := age_bounds(fact.age)) is not None \
                    and (mention := self._mention.get(fact.subject.id)) is not None:
                months = year * 12 + (fact.as_of.month or 7) - 1 - round(bounds[0] / DAYS_PER_MONTH)
                ages.append((bounds[0], len(ages), About(months // 12, mention, fact.age, year)))
        return min(ages)[2] if ages else None

    def death(self, key: str) -> Event | None:
        """A person's death, else the burial."""
        found = [self.event(key, kind) for kind in _DEATH]
        return next((each for each in found if each is not None), None)

    def birth_year(self, key: str) -> int | None:
        return None if (birth := self.birth(key)) is None else birth.year

    def living(self, key: str) -> bool:
        """Whether a person may be living: born in the boundary year or later, and no death said — of a record's date
        «after» some day, or a fold's, none is."""
        if key not in self._living:
            year = self.birth_year(key)
            self._living[key] = year is not None and year >= self.settings.boundary and not self._died(key)
        return self._living[key]

    def _died(self, key: str) -> bool:
        if any(event.date.bound is not Bound.AFTER for kind in _DEATH for event in self.events(key, kind)):
            return True
        return any(each.date is None or each.date.range != "after"
                   for kind in _DEATH for each in self.told(key, _EVENTS[kind]))

    def weddings(self, key: str, kind: type[Dated] = MarriedOn) -> Iterator[tuple[Event, str | None]]:
        """A person's weddings (or divorces) as the records date them, each with the other of the two."""
        for event in self.events(key, kind):
            assert event.mention is not None
            yield event, self._wed.get(str(event.mention.persona["id"]))

    def age(self, mention: Mention) -> float | int | str | None:
        """The age a mention's record states."""
        persona = str(mention.persona["id"])
        return next((fact.age for fact in self._facts.get(self.key(persona), ())
                     if isinstance(fact, AgedYears) and fact.subject.id == persona), None)

    # ---------------------------------------------------------------- kin

    def _by_age(self, keys: Iterable[str]) -> list[str]:
        """Kin by year of birth, else of the first mention."""
        def order(key: str) -> int:
            return self.birth_year(key) or next(iter(self.years(key)), 0)
        return sorted(keys, key=order)

    def parents(self, key: str) -> list[str]:
        """The fathers, then the mothers: more than one of either where records that name them are not joined."""
        return sorted(self._parents.get(key, ()), key=self.female)

    def children(self, key: str) -> list[str]:
        return self._by_age(self._children.get(key, ()))

    def spouses(self, key: str) -> list[str]:
        """A person's spouses, by the wedding, else by age."""
        weddings = {other: event.year or 0 for event, other in self.weddings(key) if other is not None}

        def order(spouse: str) -> int:
            return weddings.get(spouse) or self.birth_year(spouse) or next(iter(self.years(spouse)), 0)
        return sorted(self._spouses.get(key, ()), key=order)

    def siblings(self, key: str) -> tuple[list[str], list[tuple[str, list[str]]]]:
        """The full brothers and sisters, and the half ones by the parent they share: half is one whose two parents
        are known, and the person's two, and one of them alone is of both."""
        mine = self._parents.get(key, {})
        full: dict[str, None] = {}
        half: dict[str, list[str]] = {}
        for parent in self.parents(key):
            for child in self._children.get(parent, ()):
                theirs = self._parents.get(child, {})
                if child == key or child in full:
                    continue
                if len(mine) == 2 and len(theirs) == 2 and theirs.keys() != mine.keys():
                    half.setdefault(parent, []).append(child)
                else:
                    full[child] = None
        return self._by_age(full), [(parent, self._by_age(each)) for parent, each in half.items()]

    def godparents(self, key: str) -> list[tuple[str, Mention]]:
        return self._by_year(self._godparents.get(key, {}))

    def godchildren(self, key: str) -> list[tuple[str, Mention]]:
        return self._by_year(self._godchildren.get(key, {}))

    def _by_year(self, found: Mapping[str, Mention]) -> list[tuple[str, Mention]]:
        return sorted(found.items(), key=lambda each: self.year(each[1]) or 0)

    def vouched(self, key: str) -> list[tuple[list[str], Mention]]:
        """The couples a person stood surety for, each wedding once."""
        found = [(list(couple), self._mention[persona]) for persona, couple in self._vouched.get(key, {}).items()
                 if persona in self._mention]
        return sorted(found, key=lambda each: self.year(each[1]) or 0)


def _fact_date(date: vocabulary.Date) -> FactDate:
    """A fold's date as the facts' own, field for field."""
    return FactDate(date.year, date.month, date.day, date.circa, None if date.range is None else Bound(date.range),
                    date.end_year, date.end_month, date.end_day, date.end_circa)


def load(site: Site, files: Sequence[Node], persons: Node, settings: Settings) -> People:
    """The people of `site`: its records' file nodes `files`, replayed, and its folds `persons` (persons-v1)."""
    if persons.get("village") != site.village:
        raise FoldsRefused(str(t("site.persons.of_another", village=site.village, found=persons.get("village"))))
    try:
        folds = codec.decode(persons).persons
        index = Index.of([(str(node["file"]), node) for node in files])
    except (KeyError, ValueError) as error:                 # a class of no vocabulary, a file the codec refuses
        raise FoldsRefused(str(t("site.persons.unreadable", village=site.village, error=error))) from error
    facts = AssertionSet(assertions_of(index.sources, village=site.village, slots=index.slots, drafts=True,
                                       ids=NodeIds(index)))
    return People(site, folds, facts.believed(), settings)


def addresses(people: People) -> dict[str, str]:
    """The page of each person who has one: its directory from the site's root. Two of one address are the build's to
    refuse, as any two pages of one path."""
    return {key: urls.person_path(key) for key in people.pages}


def moved(people: People) -> dict[str, str | None]:
    """The pages the site had under another name (`[site.moved]`): the old directory -> the person who stands there
    now, None for a page taken down. Refused: an old address a person's page holds, and a name led nowhere."""
    held = {path: key for key, path in addresses(people).items()}
    out: dict[str, str | None] = {}
    for old in people.settings.moved:
        path, new, met = urls.person_path(old), people.settings.moved[old], {old}
        while new and not people.has_page(new) and new in people.settings.moved and new not in met:
            met.add(new)
            new = people.settings.moved[new]                # renamed twice: on to the last name
        if path in held:
            raise FoldsRefused(str(t("site.persons.moved_held", old=old, person=held[path])))
        if new and not people.has_page(new):
            raise FoldsRefused(str(t("site.persons.moved_nowhere", old=old, new=new)))
        out[path] = new or None
    return out
