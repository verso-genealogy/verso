"""Who the mentions of a village are: its person folds (`persons.json`, schema persons-v1) over its records' mentions,
the lives and the kin the records give them, and the rule of the possibly living.

A person is a fold with its mentions among the records of the site; a mention no fold names is a person of its own, of
one record. A fold's mentions are taken as it writes them, a record not yet read against its scan too: the site shows
such records, marked. What the records assert — who was born, married and died when, who is whose parent — is the facts
layer's (`verso.ru.pipeline.facts`), read off the file nodes as the GEDCOM projection reads them
(`verso.ru.pipeline.replay`); no DSL file is run.

The possibly living: a person who may have been born in the boundary year or later — `LIVING_YEARS` before the year of
the publication — and whose death neither a record nor the fold says has no page and is named on nobody's
(`People.living`). Where the evidence of the birth disagrees or is loose, the latest year it allows is taken: a name
withheld for nothing is a smaller fault than one given. The year is the
village's to write (`[site] published` of its village.toml), never the clock's: the same files make the same bytes.
"""
from __future__ import annotations

import calendar
import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Any, cast

from verso.core.folds import codec
from verso.core.folds.model import Mention as FoldMention
from verso.core.folds.model import Person as Fold
from verso.ru.ages import DAYS_PER_YEAR, age_bounds
from verso.ru.facts.model import (
    AgedYears, Assertion, AssertionSet, BaptizedOn, BornOn, Bound, BuriedOn, Dated, DiedOn, FactDate,
    GodparentOf, MarriedOn, NameClaim, ParentOf, Retracted, SpouseOf, Stated, WitnessedAt)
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
# An age no parser reads: its number of years — «на 20-м году», «9-10 лет», «1,5 года» —, and the words beside a bare
# number that leave it one of years. Any other word («9мес?», «3 сут.») may be a unit under a year.
_YEARS = re.compile(
    r"(\d+)(?:[.,]\d+)?(?:\s*(?:[-–—]|или)\s*\d+)?(?:-?[а-я]{1,2})?"                # i18n: content
    r"\s*(?:лет|лѣт|год|[лг](?![а-яѣё]))", re.IGNORECASE)                          # i18n: content
_ABOUT = re.compile(
    r"\b(?:около|примерно|приблизительно|за|под|до|от|не|или|"                    # i18n: content
    r"более|менее|больше|меньше|старше|свыше)\b", re.IGNORECASE)                  # i18n: content
GROWN = 14                      # a parent or a spouse is not younger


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


@dataclass(frozen=True)
class Siblings:
    """Brothers and sisters of one tie: `full` — both parents are shared, or the other two are written by one name;
    `half` — the other two are two persons of the folds; neither — the records do not say. `parent` is one shared."""
    keys: tuple[str, ...]
    parent: str
    full: bool = False
    half: bool = False


class People:
    """The persons of a site and their kin. A person is named by a key: the fold's id, else the persona's own."""

    def __init__(self, site: Site, folds: Sequence[Fold], facts: AssertionSet, settings: Settings) -> None:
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
        for fact in facts.believed():
            self._read(fact)
        self._doubted: dict[str, list[Assertion]] = {}      # what its author withdrew: for `living` alone
        for fact in facts:
            if isinstance(fact.basis, Retracted) and isinstance(fact, BornOn | AgedYears):
                self._doubted.setdefault(self.key(fact.subject.id), []).append(fact)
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
        maiden = said(pinned, "maiden") or said(known, "maiden")
        if maiden == surname:
            # The records know her by the birth surname alone: the married one is the fold's, if it knows it, and
            # «X (née X)» says nothing.
            married = "" if said(pinned, "surname") else said(known, "surname")
            surname, maiden = (married, maiden) if married and married != maiden else (surname, "")
        return Name(given, patronymic, surname, maiden)

    def added_name(self, key: str) -> list[str]:
        """The parts of a person's name that are the fold's and no record's."""
        name = self.name(key)

        def forms(*parts: str) -> set[str]:
            found = (model.form(mention.persona, part, "modern") for mention in self._mentions.get(key, ()) for part in parts)
            return {read[0] for read in found if read is not None}
        surnames = ("surname", "maiden_surname")
        return [said for said, parts in ((name.given, ("given",)), (name.patronymic, ("patronymic",)),
                                         (name.surname, surnames), (name.maiden, surnames))
                if said and said not in forms(*parts)]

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
        dates = self._rejected(key, kind) if kind in _EVENTS else set[FactDate]()
        return [Event(kind, fact.date, mention) for fact in self._facts.get(key, ())
                if type(fact) is kind and isinstance(fact.basis, Stated)
                and fact.date.year is not None and replace(fact.date, circa=False) not in dates
                and (mention := self._mention.get(fact.subject.id)) is not None]

    def _rejected(self, key: str, kind: type[Dated]) -> set[FactDate]:
        """The dates of an event the fold rejects; «about» a year is that year."""
        return {replace(_fact_date(each.date), circa=False) for each in self._said(key, "reject", _EVENTS[kind])
                if each.date is not None}

    def event(self, key: str, kind: type[Dated]) -> Event | None:
        """The one event of a kind that happens once: what the fold fixes — a record of that very date before it —, else the fullest date of the records — of
        two alike the earlier —, else what the fold adds to them; one known within bounds after any other."""
        recorded = sorted(self.events(key, kind), key=lambda e: (
            e.date.circa, e.date.month is None, e.date.day is None, e.date.earliest or ()))
        if fixed := [each for each in self._folded(key, "fixed", kind) if each.year is not None]:
            return next((each for each in recorded if each.date == fixed[0].date), fixed[0])
        known = self._folded(key, "known", kind)
        exact = [each for each in (*recorded, *known) if each.date.bound is None and each.year is not None]
        return next(iter([*exact, *recorded, *known]), None)

    def told_events(self, key: str, kind: type[Dated]) -> list[tuple[FactDate | None, str | None]]:
        """Every event of a kind the researcher writes: its date and its place, either alone too."""
        return [(None if each.date is None or not (each.date.year or each.date.month or each.date.day)
                 else _fact_date(each.date), each.place) for each in self.told(key, _EVENTS[kind])]

    def _folded(self, key: str, mode: str, kind: type[Dated]) -> list[Event]:
        return [Event(kind, _fact_date(each.date), None, each.place)
                for each in cast("list[Any]", self._said(key, mode, _EVENTS[kind])) if each.date is not None]

    def birth(self, key: str) -> Event | About | None:
        """A person's birth: what the fold fixes, else the date of a record, else the christening's, else the year the
        smallest recorded age gives, else a date known within bounds. A christening whose record states the age is no
        birth's date: that age is."""
        if any(each.year is not None for each in self._folded(key, "fixed", BornOn)) \
                and (fixed := self.event(key, BornOn)) is not None:
            return fixed
        loose: list[Event] = []
        for kind in _BIRTH:
            found = self.event(key, kind)
            for each in ([] if found is None else [found]) + self.events(key, kind):
                if each.year is None or (kind is BaptizedOn and each.mention is not None
                                         and self.age(each.mention) is not None):
                    continue
                if each.date.bound is None:
                    return each
                loose.append(each)
        if ages := [each for each in self._by_ages(key, self._facts.get(key, ())) if age_bounds(each.age) is not None]:
            return min(ages, key=lambda each: age_bounds(each.age) or (0.0, 0.0))
        return loose[0] if loose else None

    def _by_ages(self, key: str, facts: Iterable[Assertion], *, latest: bool = False) -> list[About]:
        """The year of birth each age of a person gives, but one the fold rejects; the `latest` it may be, or the middle
        of a record's year. Of an age no parser reads («9?», «около 9») its least number of years is taken, none
        where it may be of months."""
        rejected = {date.year for date in self._rejected(key, BornOn) if date.month is None and date.bound is None}
        out: list[About] = []
        for fact in facts:
            if not isinstance(fact, AgedYears) or fact.age is None or (year := fact.as_of.year) is None \
                    or (mention := self._mention.get(fact.subject.id)) is None:
                continue
            text = str(fact.age)
            if (bounds := age_bounds(fact.age)) is not None:
                days = bounds[0]
            elif numbers := _YEARS.findall(text) or re.findall(r"\d+", text):
                bare = not re.search(r"[^\W\d_]", _ABOUT.sub("", text))
                days = min(map(int, numbers)) * DAYS_PER_YEAR if bare or _YEARS.search(text) else 0.0
            else:
                continue
            months = days / (DAYS_PER_YEAR / 12)
            middle, last = ((year * 12 + (fact.as_of.month or month) - 1 - gone) // 12
                            for month, gone in ((7, round(months)), (12, int(months + .001))))
            if middle not in rejected:
                out.append(About(last if latest else middle, mention, fact.age, year))
        return out

    def loose(self, key: str, kind: type[Dated]) -> list[Event]:
        """The events of a kind that records know within bounds alone."""
        return [each for each in self.events(key, kind) if each.date.bound is not None]

    def death(self, key: str) -> Event | None:
        """A person's death, else the burial, else a death known within bounds: «before the roll of 1834»."""
        found = [each for kind in _DEATH if (each := self.event(key, kind)) is not None]
        found.sort(key=lambda each: each.date.bound is not None)
        return found[0] if found else None

    def birth_year(self, key: str) -> int | None:
        return None if (birth := self.birth(key)) is None else birth.year

    def living(self, key: str) -> bool:
        """Whether a person may be living: born, as far as anything tells, in the boundary year or later, and no death
        said — of a record's date «after» some day, or a fold's, none is. One nothing dates is judged by their first
        record where one names them as somebody's child, or by a dated mention of the same spouse nobody joined."""
        if key not in self._living:
            year, first = self._latest_birth(key), self._first_written(key)
            if year is None and (self._parents.get(key) or (first is not None and first < self.settings.boundary)):
                year = first
            years = [year] if year is not None else [
                other for spouse in self._spouses.get(key, ()) for each in self._spouses[spouse]
                if each != key and self.alike(each, key) and (other := self._latest_birth(each)) is not None]
            self._living[key] = any(each >= self.settings.boundary for each in years) and not self._died(key)
        return self._living[key]

    def _first_written(self, key: str) -> int | None:
        """The latest year of birth a person's records allow, whatever they date: the first one's, a parent's or a spouse's `GROWN` years
        before it."""
        own = {**self._children.get(key, {}), **self._spouses.get(key, {})}
        years = [year - GROWN * any(self.key_of(other) in own for other in self.mentions_of_record(mention.entry.id))
                 for mention in self.mentions(key) if (year := self.year(mention)) is not None]
        return min(years, default=None)

    def _latest_birth(self, key: str) -> int | None:
        """The latest year of birth the evidence allows, None where there is none. The fold's `fixed=` birth decides; a
        date weighs more than an age, a birth's more than a christening's; any but the exact date of a birth puts it no
        later than the first record allows."""
        def dates(mode: str, kind: type[Dated]) -> list[FactDate]:
            return [each.date for each in self._folded(key, mode, kind) if each.year is not None]

        def exact(found: Iterable[FactDate]) -> list[int]:
            return [date.year for date in found if date.bound is None and date.year is not None]
        fixed, written = dates("fixed", BornOn)[:1], self._first_written(key)
        first = self.settings.published if written is None else written
        born = fixed or [*(each.date for each in self.events(key, BornOn)), *dates("known", BornOn)]
        if years := exact(born):
            return max(years)
        ages = [each.year for each in self._by_ages(key, self._facts.get(key, ()), latest=True)]
        if not fixed:
            christened = exact(each.date for each in self.events(key, BaptizedOn)
                               if each.mention is not None and self.age(each.mention) is None)
            christened = christened or ([] if ages else exact([*dates("fixed", BaptizedOn), *dates("known", BaptizedOn)]))
            if christened:
                return min(max(christened), first)
        for date in born:                                   # each within bounds
            assert date.year is not None
            low = date.year if date.bound is not Bound.BEFORE else 0
            high = {Bound.BEFORE: date.year, Bound.BETWEEN: date.end_year or date.year}.get(
                date.bound or Bound.AFTER, self.settings.published)
            if fixed:
                ages = [min(max(year, low), high) for year in ages]
            elif ages and low:
                ages.append(low if date.bound is Bound.AFTER else min(high, max(first, low)))
        if ages:
            return min(max(ages), first)
        if born:
            return max(max(min(date.end_year or date.year or 0, first), 0) if date.bound is not Bound.AFTER
                       else max(first, date.year or 0) for date in born)
        doubted = self._doubted.get(key, ())
        withdrawn = [*(fact.date.year for fact in doubted if isinstance(fact, BornOn) and fact.date.year is not None),
                     *(each.year for each in self._by_ages(key, doubted, latest=True))]
        # A word withdrawn may hide a person, never show one.
        return first if any(min(year, first) >= self.settings.boundary for year in withdrawn) else None

    def _died(self, key: str) -> bool:
        if any(event.date.bound is not Bound.AFTER for kind in _DEATH for event in self.events(key, kind)):
            return True
        return bool(self.told(key, vocabulary.CauseOfDeath)) or any(
            place is not None if date is None else date.bound is not Bound.AFTER
            for kind in _DEATH for date, place in self.told_events(key, kind))

    def weddings(self, key: str, kind: type[Dated] = MarriedOn) -> Iterator[tuple[Event, str | None]]:
        """A person's weddings (or divorces) as the records date them, each with the other of the two; one a later act
        names again is told by its own record."""
        days: set[FactDate] = set()
        for event in sorted(self.events(key, kind), key=lambda e: e.mention is None or (
                e.mention.entry.node.get("kind") != "marriage")):
            assert event.mention is not None
            if event.date.day is not None and event.date in days:
                continue
            days.add(event.date)
            yield event, self._wed.get(str(event.mention.persona["id"]))

    def age(self, mention: Mention) -> float | int | str | None:
        """The age a mention's record states — of a roll, the one of its own year and not of the roll before."""
        persona, year = str(mention.persona["id"]), self.year(mention)
        roll = mention.entry.node.get("kind") == "household"
        return next((fact.age for fact in self._facts.get(self.key(persona), ())
                     if isinstance(fact, AgedYears) and fact.subject.id == persona
                     and not (roll and fact.as_of.year != year)), None)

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

    def alike(self, one: str, other: str) -> bool:
        """Whether two may be one person the folds have not joined: written by one name and patronymic."""
        if one == other:
            return True
        if one in self.folds and other in self.folds:
            return False
        a, b = self.name(one), self.name(other)
        return bool(a.given and a.patronymic) and (a.given, a.patronymic) == (b.given, b.patronymic) \
            and self.female(one) is self.female(other)

    def grouped(self, keys: Sequence[str]) -> list[list[str]]:
        """Kin of one part — fathers, wives —, those alike together, one of the folds first. A mention alike to two of the
        folds is neither's."""
        groups = [[key] for key in keys if key in self.folds]
        loose: list[list[str]] = []
        for key in keys:
            if key in self.folds:
                continue
            if len(alike := [each for each in groups if self.alike(each[0], key)]) == 1:
                alike[0].append(key)
            elif (group := next((each for each in loose if self.alike(each[0], key)), None)) is not None:
                group.append(key)
            else:
                loose.append([key])
        place = {key: n for n, key in enumerate(keys)}
        return sorted([*groups, *loose], key=lambda group: min(place[each] for each in group))

    def siblings(self, key: str) -> list[Siblings]:
        """The brothers and sisters: the full, the half by the parent they share, those of whom the records do not say
        which they are."""
        mine = self._parents.get(key, {})
        found: dict[tuple[bool, bool, str], list[str]] = {}
        placed = {key}
        for parent in self.parents(key):
            for child in self._children.get(parent, ()):
                if child in placed:
                    continue
                placed.add(child)
                women = not self.female(parent)             # the other parent's side
                ours, theirs = ([each for each in parents if self.female(each) is women]
                                for parents in (mine, self._parents.get(child, {})))
                known = [each for each in self._spouses.get(parent, ()) if each in self.folds]
                # A mention alike to two of the folds is neither's: whose child theirs is, nobody knows.
                full = any(a == b or (self.alike(a, b) and sum(self.alike(b if a in self.folds else a, each)
                                                               for each in known) < 2) for a in ours for b in theirs)
                half = not full and bool(ours and theirs) and all(each in self.folds for each in (*ours, *theirs))
                found.setdefault((full, half, "" if full else parent), []).append(child)
        return [Siblings(tuple(self._by_age(each)), parent or next(iter(mine)), full, half)
                for (full, half, parent), each in sorted(found.items(), key=lambda item: (not item[0][0], not item[0][1]))]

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


def _on_a_calendar(year: int | None, month: int | None, day: int | None) -> bool:
    """Whether a year may hold such a month and day; a leap year where none is given, or by the old style's rule."""
    if month is not None and not 1 <= month <= 12:
        return False
    leap = year is None or year % 4 == 0
    last = 31 if month is None else calendar.monthrange(2000 if leap else 2001, month)[1]
    return day is None or 1 <= day <= last


def _check_dates(folds: Iterable[Fold]) -> None:
    """A month or a day no calendar has is the fold's mistake, said as one."""
    for fold in folds:
        for value in fold.options.values():
            for written in value if isinstance(value, tuple) else (value,):
                for fact in getattr(written, "facts", (written,)):
                    date = getattr(fact, "date", None)
                    if date is not None and not (_on_a_calendar(date.year, date.month, date.day)
                                                 and _on_a_calendar(date.end_year, date.end_month, date.end_day)):
                        raise FoldsRefused(str(t("site.persons.bad_date", person=fold.id, date=date)))


def load(site: Site, files: Sequence[Node], persons: Node, settings: Settings) -> People:
    """The people of `site`: its records' file nodes `files`, replayed, and its folds `persons` (persons-v1)."""
    if persons.get("village") != site.village:
        raise FoldsRefused(str(t("site.persons.of_another", village=site.village, found=persons.get("village"))))
    try:
        folds = codec.decode(persons).persons
        index = Index.of([(str(node["file"]), node) for node in files])
    except (KeyError, ValueError) as error:                 # a class of no vocabulary, a file the codec refuses
        raise FoldsRefused(str(t("site.persons.unreadable", village=site.village, error=error))) from error
    _check_dates(folds)
    facts = AssertionSet(assertions_of(index.sources, village=site.village, slots=index.slots, drafts=True,
                                       ids=NodeIds(index)))
    return People(site, folds, facts, settings)


def addresses(people: People) -> dict[str, str]:
    """The page of each person who has one: its directory from the site's root. Two of one address are the build's to
    refuse, as any two pages of one path."""
    return {key: urls.person_path(key) for key in people.pages}


def moved(people: People) -> dict[str, str | None]:
    """The pages the site had under another name (`[site.moved]`): the old directory -> the person who stands there
    now, None for a page taken down. Refused: an old address a person's page holds, and a name led nowhere."""
    held = {path: key for key, path in addresses(people).items()}
    out: dict[str, str | None] = {}
    by: dict[str, str] = {}
    for old in people.settings.moved:
        path, new, met = urls.person_path(old), people.settings.moved[old], {old}
        while new and not people.has_page(new) and new in people.settings.moved and new not in met:
            met.add(new)
            new = people.settings.moved[new]                # renamed twice: on to the last name
        if path in held:
            raise FoldsRefused(str(t("site.persons.moved_held", old=old, person=held[path])))
        if by.setdefault(path, old) != old:
            raise FoldsRefused(str(t("site.persons.moved_twice", first=by[path], second=old)))
        if new and not people.has_page(new):
            raise FoldsRefused(str(t("site.persons.moved_nowhere", old=old, new=new)))
        out[path] = new or None
    return out
