"""Where two records of one person contradict each other, told record by record.

`verso facts --check` and `verso death-age` ask a village and print a report by
person. A reader stands elsewhere: at one record, on its card, or at one person,
on their page. `contradictions` asks the same checks — the functions of
`verso.ru.facts.checks`, their thresholds — and hands each finding to the records
it is about: which one, where in it the person stands, what to say there, and
which records say otherwise.

Two things are handed in, and nothing is read: the assertions, drafts included
(a card is where a draft gets read), and the folds — which mentions the corpus
says are one person. An age at death needs no fold: the child is found by the
names, as `verso death-age` finds them.

**Where a finding stands.** Where it can be answered. A patronymic is told to the
records that stand apart from the most of them, never to the many that agree. An
age at death is told to the death; the birth it was measured from learns of it as
a `note`. A roll's birth a year or two from the metric book's is a `note` at the
roll: rolls are rarely exact.

**Reckoning one record again.** `keys_of` names what a record is compared by, and
`scope` the records that must be read, and the findings that must be replaced,
once that record has changed.

A change of landlord or of estate is not here: it contradicts nothing. Neither is
anything one record says of itself (`verso.ru.facts.signals`).
"""
from __future__ import annotations

from calendar import Month
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from verso.ru.church_calendar.julian import JulianDate
from verso.ru.facts.checks.birth_days import BirthDayFinding, birth_day_findings
from verso.ru.facts.checks.births import birth_claims_of, birth_gap, birth_span
from verso.ru.facts.checks.dates import date_order_findings
from verso.ru.facts.checks.deaths import death_claims
from verso.ru.facts.checks.fathers import FatherClaim, father_findings
from verso.ru.facts.checks.parenthood import posthumous_births, premarital_births
from verso.ru.facts.checks.stated_age import STATED_AGE_LINKS, stated_age_findings
from verso.ru.facts.identity import Identity, IdentityKey, kin_identity
from verso.ru.facts.model import (
    UNNUMBERED, AgedYears, Assertion, AssertionSet, BaptizedOn, BornOn, Bound, BuriedOn, Citation, Dated, DiedOn, FactDate, KinOf,
    MarriedOn, NameClaim, ParentOf, Persona, Record, Retracted, SurvivedUntil)
from verso.ru.gender import Gender
from verso.ru.messages import PACKAGE, Message, form

__all__ = ["ANSWERS", "CHECKS", "LEVELS", "Contradiction", "Key", "Other", "Scope", "contradictions", "keys_of", "scope", "told_once"]

#: What a contradiction is about, in the order a card lists them. The names are stable: a decision is kept by them.
CHECKS: tuple[str, ...] = ("father", "born", "died", "order", "premarital", "posthumous", "birth_day", "death_age")
#: How much it asks: a `check` is to be looked at, a `hint` may be, a `note` says what another record makes of this one.
LEVELS: tuple[str, ...] = ("check", "hint", "note")
#: check → the keys of the record's `written` that answer it: «так в подлиннике», and «another child of the name».
ANSWERS: dict[str, tuple[str, ...]] = {"death_age": ("source_age_error", "namesake")}

_ROLL = "census"
#: An age under this many years is told in months: the birth it gives is named to the month.
_INFANT_YEARS = 2.0
_RecordId = tuple[str, str, int, str, int]


@dataclass(frozen=True)
class Other:
    """A record of the other side: its id, the person's place in it, its name and what it says."""
    record: str
    slot: str
    label: Message
    value: Message


@dataclass(frozen=True)
class Contradiction:
    """What one record's card says of one person: that `others` tell it otherwise."""
    check: str                      # one of CHECKS
    level: str                      # one of LEVELS
    confidence: str                 # "HIGH" | "LOW" — the finding's own
    person: str                     # the fold's id; "" for an age at death of a child no fold holds
    record: str                     # the record it stands at
    slot: str                       # the person's place in it, as its id ends: "child", "member3", "godfather"
    at: str                         # the field: "patronymic", "father" (his name), "age", "birth.day", "birth.year" …; "" — the record
    said: Message                   # what is wrong; a param may itself be a message (a date, a record's name)
    why: Message                    # what makes the two one person
    value: Message                  # what this record says
    others: tuple[Other, ...]       # the records that say otherwise, the one `said` names first
    mentions: tuple[str, ...]       # every mention the contradiction rests on
    owner: str                      # whose finding it is: what `Scope.holds` asks

    @property
    def answers(self) -> tuple[str, ...]:
        """The fields of the record that answer it; a note is answered elsewhere."""
        return ANSWERS.get(self.check, ()) if self.level != "note" else ()


# --------------------------------------------------------------------------- #
# How it is said
# --------------------------------------------------------------------------- #

def _said(key: str, **params: object) -> Message:
    return Message(PACKAGE, f"facts.across.{key}", params)


def _on(day: JulianDate) -> FactDate:
    return FactDate(year=day[0], month=day[1], day=day[2])


def _day(year: int, month: int | None, day: int | None) -> Message:
    """«5 марта 1917», «марта 1917 года», «1917 года»: a date as it follows a preposition."""
    if month is None:
        return _said("date.year", year=year)
    if day is None:
        return _said("date.month", year=year, month=_month(month, "gen"))
    return _said("date.day", year=year, month=_month(month, "gen"), day=day)


def _month(month: int, case: str) -> Message:
    return form("month", Month(month).name.lower(), case)


def _when(at: FactDate) -> Message:
    """When something happened, as it stands after a verb: «5 марта 1917», «в марте 1917 года», «до 1850 года»."""
    if at.year is None:
        return _said("when.unknown")
    start = _day(at.year, at.month, at.day)
    if at.bound is Bound.BEFORE:
        return _said("when.before", date=start)
    if at.bound is Bound.AFTER:
        return _said("when.after", date=start)
    if at.end_year is not None:
        return _said("when.between", start=start, end=_day(at.end_year, at.end_month, at.end_day))
    if at.circa:
        return _said("when.about", date=start)
    if at.month is None:
        return _said("when.year", year=at.year)
    if at.day is None:
        return _said("when.month", year=at.year, month=_month(at.month, "prep"))
    return _said("when.day", date=start)


def _kind(cite: Citation, claim: Assertion | None = None) -> str:
    """The kind of the record as it is named: a christening is one where the christening is what is told."""
    return "baptism" if cite.record_kind == "birth" and isinstance(claim, BaptizedOn) else cite.record_kind


def _label(cite: Citation, case: str = "nom", claim: Assertion | None = None) -> Message:
    """A record by its name: «рождение № 1, 1912», «роспись 1850, двор 12»."""
    kind, year = _kind(cite, claim), cite.year or "????"
    if kind == "external":              # a card has no number a reader would know it by, and may be of no year
        return _said(f"record.external.{case}", year=year) if cite.year else _said(f"record.external.{case}_undated")
    if cite.record_num == UNNUMBERED:
        return _said(f"record.{kind}.{case}_unnumbered", year=year)
    return _said(f"record.{kind}.{case}", year=year, number=cite.number(sign=False))


def _short(cite: Citation, case: str = "nom") -> Message:
    """A record whose kind the sentence says already: «№ 7, 1847»."""
    if cite.record_num == UNNUMBERED:
        return _said(f"record.short_unnumbered.{case}", year=cite.year or "????")
    return _said("record.short", year=cite.year or "????", number=cite.number(sign=False))


#: The end of a mention's id → the word of the catalog's `forms.role`; a pair is by the person's sex.
_ROLES: dict[str, str | tuple[str, str]] = {
    "father": "father", "mother": "mother", "child": "child", "groom": "groom", "bride": "bride", "husband": "husband",
    "wife": "wife", "deceased": ("deceased_male", "deceased_female"), "godfather": "godfather", "godmother": "godmother",
    "relative": ("relative", "relative_female"), "witness": "witness", "godparent": ("godfather", "godmother")}


def _whose(slot: str, gender: Gender | None, kind: str) -> Message:
    """Whose the word is: «отца», «восприемницы», «этого человека». A wedding's witness is its surety."""
    role = _ROLES.get(slot.rstrip("0123456789"))
    if role == "witness" and kind == "marriage":
        role = "surety"
    if isinstance(role, tuple):
        role = role[gender == Gender.FEMALE]
    if role is None:
        return _said("whose.person")
    return _said("whose.deceased" if role.startswith("deceased") else "whose.role", role=form("role", role, "gen"))


# --------------------------------------------------------------------------- #
# What is read off the assertions once
# --------------------------------------------------------------------------- #

@dataclass
class _Reading:
    """The assertions, looked up by the mention and by the record."""
    folds: Mapping[str, str]
    records: dict[_RecordId, str] = field(default_factory=dict[_RecordId, str])
    personas: dict[_RecordId, dict[str, None]] = field(default_factory=dict[_RecordId, dict[str, None]])
    names: dict[str, NameClaim] = field(default_factory=dict[str, NameClaim])
    born: dict[tuple[_RecordId, str], BornOn] = field(default_factory=dict[tuple[_RecordId, str], BornOn])
    dated: dict[_RecordId, list[Dated]] = field(default_factory=dict[_RecordId, list[Dated]])

    @classmethod
    def of(cls, facts: AssertionSet, folds: Mapping[str, str]) -> _Reading:
        out = cls(folds)
        for a in facts:
            rid, who = a.cite.record_id, a.subject.id
            out.records.setdefault(rid, who.rsplit("/", 1)[0])
            out.personas.setdefault(rid, {})[who] = None
            if isinstance(a, NameClaim):
                out.names.setdefault(who, a)
            elif isinstance(a, Dated):
                out.dated.setdefault(rid, []).append(a)
                if isinstance(a, BornOn):
                    out.born.setdefault((rid, a.cite.locator), a)
        return out

    def identity(self) -> Identity:
        def of(_record: Record) -> Callable[[Persona], IdentityKey | None]:
            return lambda who: (self.folds[who.id],) if who.id in self.folds else None
        return of

    def record(self, cite: Citation) -> str:
        return self.records[cite.record_id]

    def mentions(self, person: str, cite: Citation) -> list[str]:
        """Where the record names the person: once, but for a roll that writes them twice."""
        return [who for who in self.personas[cite.record_id] if self.folds.get(who) == person]

    def mention(self, person: str, cite: Citation) -> str:
        """The person's one mention in the record: the one the claim was read of, else the first."""
        held = self.mentions(person, cite)
        return next((who for who in held if who.endswith(f"/{cite.locator}")), held[0])

    def named(self, who: str) -> tuple[Message | str, str]:
        """The given name as the record writes it, and the sex a verb agrees with; «этот человек» of a name unread."""
        claim = self.names.get(who)
        given = (claim.given_written or claim.given) if claim is not None else None
        if not given or given == "?":
            return _said("whose.nobody"), "m"
        return given, self.sex(who)

    def gender(self, who: str) -> Gender | None:
        claim = self.names.get(who)
        return claim.gender if claim is not None else None

    def sex(self, who: str) -> str:
        return "f" if self.gender(who) == Gender.FEMALE else "m"


def _slot(who: str) -> str:
    return who.rsplit("/", 1)[1]


@dataclass(frozen=True)
class _Side:
    """One claim of a finding: whose, where it was read, what it says and the field that says it."""
    who: str
    cite: Citation
    value: Message
    at: str
    claim: Any = None


_EVENTS: dict[type[Dated], str] = {BornOn: "birth", BaptizedOn: "baptism", MarriedOn: "marriage", DiedOn: "death", BuriedOn: "burial"}


def _year(claim: Any) -> int | None:
    """The year a birth, or an age, puts the birth in."""
    if isinstance(claim, AgedYears):
        span = birth_span(claim)
        return span.last_year if span is not None else None
    return claim.date.year


def _about(claim: AgedYears, against: Any = None) -> Message:
    """The birth an age gives, as a reader counts it: the year it was told in less the years told. The month too, where
    the age was told of to the month, of a child under two and where the birth it is held `against` is of that same
    year: by the year alone the two would contradict nothing."""
    span = birth_span(claim)
    if span is None:
        return _said("date.unknown")
    close = span.stated_years < _INFANT_YEARS or (against is not None and _year(against) == span.last_year)
    return _day(span.last_year, date.fromordinal(span.last).month if close and claim.as_of.month is not None else None, None)


def _event_name(claim: Dated) -> Message:
    return Message(PACKAGE, f"facts.event.{_EVENTS[type(claim)]}", {})


def _side(who: str, claim: Any, against: Any = None) -> _Side:
    """The side a dated claim, or an age, stands on."""
    if isinstance(claim, AgedYears):
        return _Side(who, claim.cite, _said("value.about", date=_about(claim, against)), "age", claim)
    if isinstance(claim, SurvivedUntil):
        return _Side(who, claim.cite, _said("value.alive", when=_when(claim.date)), "", claim)
    event = _EVENTS[type(claim)]
    return _Side(who, claim.cite, _said("value.event", event=_event_name(claim), when=_when(claim.date)),
                 f"{event}.{'day' if claim.date.day is not None else 'month' if claim.date.month is not None else 'year'}", claim)


# --------------------------------------------------------------------------- #
# The finding, from the side of one record
# --------------------------------------------------------------------------- #

@dataclass
class _Found:
    """The lines gathered so far, one to a record, a place, a check and a person: a second pair of the same adds its
    record to the first."""
    reading: _Reading
    lines: dict[tuple[str, ...], Contradiction] = field(default_factory=dict[tuple[str, ...], Contradiction])

    def add(self, check: str, person: str, mine: _Side, others: Iterable[_Side], said: Message, *, level: str = "check",
            confidence: str = "HIGH", why: Message | None = None, at: str | None = None, owner: str = "",
            beside: Iterable[str] = ()) -> None:
        record, slot = self.reading.record(mine.cite), _slot(mine.who)
        owner = owner or f"person:{person}"
        sides = list({(s.who, str(s.value)): s for s in others}.values())
        theirs = tuple(Other(self.reading.record(s.cite), _slot(s.who), _label(s.cite, claim=s.claim), s.value) for s in sides)
        mentions = tuple(dict.fromkeys((mine.who, *(s.who for s in sides), *beside)))
        key = (record, slot, check, owner)
        line = Contradiction(
            check=check, level=level, confidence=confidence, person=person, record=record, slot=slot,
            at=mine.at if at is None else at, said=said, why=why if why is not None else _said("why.fold"), value=mine.value,
            others=theirs, mentions=mentions, owner=owner)
        held = self.lines.get(key)
        if held is None:
            self.lines[key] = line
        else:           # the first says it, unless the later asks more of the reader
            self.lines[key] = _joined(held, line) if _stronger(held, line) == held.level else _joined(line, held)


def _fathers(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading

    def side(person: str, c: FatherClaim) -> _Side:
        named = bool(c.stems)
        value = _said("value.father" if named else "value.patronymic", name=c.written)
        return _Side(reading.mention(person, c.cite), c.cite, value, "father" if named else "patronymic", c)

    for f in father_findings(facts, reading.identity()):
        if not f.across:
            continue
        # A patronymic no record wrote was made of the father beside it: the record says him.
        named = {c.cite.record_id: c for group in f.groups for c in group if c.stems}
        groups = [[side(f.canonical, c if c.own else named.get(c.cite.record_id, c)) for c in group] for group in f.groups]
        for group in groups[1:]:
            for mine in group:
                apart = [s for s in groups[0] if s.cite.record_id != mine.cite.record_id]
                if not apart:           # the record is of both groups: what it says of itself is not said here
                    continue
                told, count = _most(apart)
                apart.sort(key=lambda s: (s.at != told.at, s.claim.written != told.claim.written))
                params = {"whose": _whose(_slot(mine.who), reading.gender(mine.who), mine.cite.record_kind), "name": told.claim.written}
                said = (_said(f"father.{told.at}_in", record=_label(told.cite, "prep"), **params) if count == 1
                        else _said(f"father.{told.at}_in_many", count=count, **params))
                found.add("father", f.canonical, mine, apart, said, confidence=f.confidence)


def _most(sides: list[_Side]) -> tuple[_Side, int]:
    """What the most of the records say, and how many say it: a patronymic is told in the words of the field, a father's
    name only where nobody writes one. One name in two spellings is one, and is told in the commoner."""
    words = [s for s in sides if s.at == "patronymic"] or sides
    of: dict[str, list[_Side]] = {}
    for s in words:
        of.setdefault(s.claim.raw or s.claim.said, []).append(s)
    held = max(of.values(), key=lambda g: len({s.cite.record_id for s in g}))
    spelt = Counter(s.claim.written for s in held)
    return max(held, key=lambda s: spelt[s.claim.written]), len({s.cite.record_id for s in held})


def _born_said(reading: _Reading, mine: _Side, other: _Side) -> Message:
    """Two births of one person, from the side of `mine`: each of the two is told by a date or by an age."""
    name, sex = reading.named(mine.who)
    if isinstance(mine.claim, AgedYears) and isinstance(other.claim, AgedYears):
        return _said(f"born.two_ages.{sex}", name=name, date=_about(mine.claim, other.claim), record=_label(other.cite, "prep"),
                     other=_about(other.claim, mine.claim))
    if isinstance(mine.claim, AgedYears):
        return _born_by_age(reading, mine, other)
    if isinstance(other.claim, AgedYears):
        return _said(f"born.by_other_age.{sex}", name=name, date=_about(other.claim, mine.claim), record=_label(other.cite, "prep"))
    if other.cite.record_kind == "birth":
        return _said("born.twice", record=_short(other.cite, "prep"))
    return _said("born.told", record=_label(other.cite, "prep"), when=_when(other.claim.date))


def _born_by_age(reading: _Reading, mine: _Side, other: _Side) -> Message:
    """«По возрасту Анна родилась около 1914 года, а рождение № 1 записано 5 марта 1917.»"""
    (name, sex), about, when = reading.named(mine.who), _about(mine.claim, other.claim), _when(other.claim.date)
    if other.cite.record_kind != "birth":
        return _said(f"born.by_age_told.{sex}", name=name, date=about, record=_label(other.cite, "prep"), when=when)
    return _said(f"born.by_age.{sex}", name=name, date=about, record=_label(other.cite, "bare", other.claim), when=when)


def _births(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading
    for f in birth_claims_of(facts, reading.identity()):
        [person] = f.who
        assert person is not None
        sides = [_side(reading.mention(person, c.cite), c) for c in f.claims]
        for mine in sides:
            apart = [(gap.years, n, s) for n, s in enumerate(sides) if (gap := birth_gap(mine.claim, s.claim)) is not None]
            if not apart:
                continue
            others = [_side(s.who, s.claim, mine.claim) for _, _, s in sorted(apart, key=lambda t: (-t[0], t[1]))]
            mine = _side(mine.who, mine.claim, others[0].claim)
            found.add("born", person, mine, others, _born_said(reading, mine, others[0]), confidence=f.confidence,
                      at=mine.at if mine.at == "age" else "")


def _two_deaths(found: _Found, person: str, one: _Side, other: _Side, confidence: str = "HIGH") -> None:
    for mine, theirs in ((one, other), (other, one)):
        said = (_said("died.twice", record=_short(theirs.cite, "prep")) if theirs.cite.record_kind == "death"
                else _said("died.told", record=_label(theirs.cite, "prep"), when=_when(theirs.claim.date)))
        found.add("died", person, mine, [theirs], said, confidence=confidence, at="")


def _deaths(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading
    for f in death_claims(facts, reading.identity()):
        for left, right, _days in sorted(f.pairs, key=lambda p: -p[2]):
            one, other = (_side(reading.mention(f.canonical, c.cite), c) for c in (left, right))
            _two_deaths(found, f.canonical, one, other, f.confidence)


def _roll_birth(kind: str, left: Dated, right: Dated) -> bool:
    """A roll's birth later than the christening: a year or two counted short, no order of a life."""
    return kind == "baptism_before_birth" and _ROLL in (left.cite.record_kind, right.cite.record_kind)


def _orders(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading
    for person, rows in date_order_findings(facts, reading.identity())[1].items():
        for kind, _event, _reference, left, right in rows:
            early, late = (_side(reading.mention(person, c.cite), c) for c in (left, right))
            if _roll_birth(kind, left, right):
                _roll_note(found, person, late, early)
                continue
            if kind == "baptism_before_birth" and _told(found, person, early, late, "born", "birth_day"):
                continue                # two births already, or two days of one: the christening is the earlier one's
            if kind == "burial_before_death":       # two deaths, the one's burial before the other
                _two_deaths(found, person, early, late)
                continue
            found.add("order", person, late, [early], _said("order.earlier", event=_event_name(left), when=_when(left.date)))
            if isinstance(right, SurvivedUntil):
                said = _said("order.alive", when=_when(right.date))
            else:
                said = _said("order.later", event=_event_name(right), when=_when(right.date))
            found.add("order", person, early, [late], said)


def _told(found: _Found, person: str, one: _Side, other: _Side, *checks: str) -> bool:
    """Whether the record of `one` is told already, by one of `checks`, that the record of `other` says otherwise."""
    lines = (found.lines.get((found.reading.record(one.cite), _slot(one.who), check, f"person:{person}")) for check in checks)
    return any(found.reading.record(other.cite) in {o.record for o in held.others} for held in lines if held is not None)


def _roll_note(found: _Found, person: str, roll: _Side, other: _Side, *, confidence: str = "HIGH", style: str = "") -> None:
    """What a roll makes of the year a person was born, beside the book that dates it. Said at the roll alone, and not
    where the two are already two births no one life can hold."""
    reading = found.reading
    if roll.cite.record_kind != _ROLL:
        roll, other = other, roll
    if other.cite.record_kind == _ROLL or _told(found, person, roll, other, "born", "birth_day"):
        return
    if style:
        said = _said(f"birth_day.{style}", when=_when(other.claim.date))
    elif other.cite.record_kind == "birth":
        name, sex = reading.named(roll.who)
        said = _said(f"birth_day.roll.{sex}", name=name, told=_when(roll.claim.date),
                     record=_label(other.cite, "bare", other.claim), when=_when(other.claim.date))
    else:
        said = _said("birth_day.other", when=_when(other.claim.date))
    found.add("birth_day", person, roll, [other], said, level="note", confidence=confidence)


def _birth_days(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading

    def side(f: BirthDayFinding, at: tuple[JulianDate, Citation]) -> _Side:
        day, cite = at
        claim = BornOn(subject=Persona(reading.mention(f.person, cite)), cite=cite, basis=reading.born[(cite.record_id, cite.locator)].basis,
                       date=_on(day))
        return _side(claim.subject.id, claim)

    for f in birth_day_findings(facts, reading.identity(), every_record=True):
        first, second = side(f, f.first), side(f, f.second)
        rolls = [s.cite.record_kind == _ROLL for s in (first, second)]
        if any(rolls) and not all(rolls):
            style = ("new_style" if rolls[0] else "old_style") if f.style else ""
            _roll_note(found, f.person, first, second, confidence=f.confidence, style=style)
            continue
        for mine, other, style in ((first, second, "new_style"), (second, first, "old_style")):
            found.add("birth_day", f.person, mine, [other],
                      _said(f"birth_day.{style if f.style else 'other'}", when=_when(other.claim.date)), confidence=f.confidence)


def _claim(reading: _Reading, cite: Citation, *kinds: type[Dated], to_the_day: bool = False) -> Dated:
    """The claim a finding about kin was read of: the first of `kinds` that `cite` cites. The finding holds the bound it
    reckoned with («31 декабря 1853» of «около 1851»)."""
    return next(a for kind in kinds for a in reading.dated[cite.record_id]
                if isinstance(a, kind) and a.cite == cite and (a.date.day is not None or not to_the_day))


def _kin(found: _Found, facts: AssertionSet) -> None:
    """A child before the parents' wedding, a child after a parent's death: each of the two records is told."""
    reading, identity = found.reading, found.reading.identity()

    def side(person: str, claim: Dated) -> _Side:       # it stands at the parent, whosever the event is
        return replace(_side(reading.mention(person, claim.cite), claim), at="")

    def child_of(person: str, cite: Citation) -> _Side:
        return side(person, _claim(reading, cite, BornOn, BaptizedOn, to_the_day=True))

    for f in premarital_births(facts, identity):
        child = child_of(f.father, f.child_cite)
        wedding = side(f.father, _claim(reading, f.wedding_cite, MarriedOn))
        mothers = [m for cite in (f.child_cite, f.wedding_cite) for m in reading.mentions(f.mother, cite)]
        married = f.wedding_cite.record_kind == "marriage"
        found.add("premarital", f.father, child, [wedding],
                  _said("premarital.child", record=_short(f.wedding_cite) if married else _label(f.wedding_cite)),
                  confidence=f.confidence, beside=mothers)
        found.add("premarital", f.father, wedding, [child],
                  _said("premarital.wedding", record=_label(f.child_cite, claim=child.claim)), confidence=f.confidence, beside=mothers)
    for f in posthumous_births(facts, identity):
        child, death = child_of(f.parent, f.child_cite), side(f.parent, _claim(reading, f.death_cite, DiedOn, BuriedOn))
        found.add("posthumous", f.parent, child, [death], _said(f"posthumous.child_{f.role}", record=_label(f.death_cite)),
                  confidence=f.confidence)
        found.add("posthumous", f.parent, death, [child],
                  _said(f"posthumous.death_{f.role}", record=_label(f.child_cite, claim=child.claim)), confidence=f.confidence)


def _for_ages(facts: Iterable[Assertion]) -> AssertionSet:
    """What `verso death-age` compares: the ages of the death records against the births the birth records date. The
    ages a birth record writes are its parents'."""
    return AssertionSet(a for a in facts if a.cite.record_kind == "death" or (
        a.cite.record_kind == "birth" and not isinstance(a, AgedYears)))


def _death_ages(found: _Found, facts: AssertionSet) -> None:
    reading = found.reading
    compared = _for_ages(facts)
    ages = {(a.cite.record_id, a.subject.id): a for a in compared.of(AgedYears)}
    for f in stated_age_findings(compared):
        birth = reading.born[(f.origin.cite.record_id, f.origin.cite.locator)]
        death, child = _side(f.subject.id, ages[(f.cite.record_id, f.subject.id)], birth), _side(birth.subject.id, birth)
        person, child_person = (reading.folds.get(s.who, "") for s in (death, child))
        why = _said("why.fold") if person and person == child_person else _said("why.names")
        owner = f"death:{reading.record(f.cite)}"
        found.add("death_age", person, death, [child], _born_by_age(reading, death, child),
                  level="check" if f.confidence == "HIGH" else "hint", confidence=f.confidence, why=why, owner=owner)
        found.add("death_age", child_person, child, [death], _born_said(reading, child, death), level="note",
                  confidence=f.confidence, why=why, at="", owner=owner)


def _by_record(facts: Iterable[Assertion]) -> AssertionSet:
    """The assertions record by record, by the year and the record's id, and cited so: the order they were read in —
    which files, how many records before — is not the record's own, and one read alone has none. What is said must not
    hang on it: of two records that disagree and nothing more, the later one stands apart."""
    of: dict[str, list[Assertion]] = {}
    cites: dict[tuple[str, Citation], Citation] = {}
    for a in facts:
        if isinstance(a.basis, Retracted):
            continue
        record = a.subject.id.rsplit("/", 1)[0]
        cite = cites.get((record, a.cite))
        if cite is None:
            # A household its roll leaves unnumbered is counted off it, and its id says so by «_»: no number to be told by.
            uncounted = a.cite.record_kind == _ROLL and record.rsplit("/", 1)[1].startswith("_")
            number = UNNUMBERED if uncounted else a.cite.record_num
            cite = cites[(record, a.cite)] = replace(
                a.cite, village="", source_file=f"{a.cite.year or 0:04d} {record}", record_num=number, entry=0)
        of.setdefault(cite.source_file, []).append(replace(a, cite=cite))
    return AssertionSet(a for _, held in sorted(of.items()) for a in held)


def contradictions(facts: Iterable[Assertion], folds: Mapping[str, str]) -> list[Contradiction]:
    """What the records say against each other, by the record it is to be said at.

    `facts` are a village's assertions, or those of a `Scope`, in any order; what the author has withdrawn is left out
    here. `folds` is mention → person, by the ids of the records JSON (`persons.json`)."""
    believed = _by_record(facts)
    found = _Found(_Reading.of(believed, folds))
    for ask in (_fathers, _births, _deaths, _birth_days, _orders, _kin, _death_ages):
        ask(found, believed)
    order = {check: n for n, check in enumerate(CHECKS)}
    return sorted(found.lines.values(), key=lambda c: (c.record, LEVELS.index(c.level), order[c.check], c.slot, c.owner))


def told_once(lines: Iterable[Contradiction]) -> list[Contradiction]:
    """The lines of one record, or of one person, as a reader is shown them. An age at death against a birth of the same
    person is found twice, by the fold and by the names. Here the pair is told once: at the death by the line that can be
    answered, with every record the fold sets against it, at the birth by the fold's.

    `contradictions` keeps both. They are two owners' findings, and each is replaced by its own (`Scope`)."""
    held = list(lines)
    for age in [c for c in held if c.check == "death_age"]:
        there = {(o.record, o.slot) for o in age.others}
        fold = next((c for c in held if c.check == "born" and (c.record, c.slot) == (age.record, age.slot)
                     and there <= {(o.record, o.slot) for o in c.others}), None)
        if fold is None:
            continue
        kept, gone = (fold, age) if age.level == "note" else (age, fold)
        held[held.index(kept)] = replace(_joined(kept, gone), level=_stronger(kept, gone), why=fold.why, person=fold.person)
        held.remove(gone)
    return held


def _stronger(one: Contradiction, other: Contradiction) -> str:
    return min(one.level, other.level, key=LEVELS.index)


def _joined(lead: Contradiction, more: Contradiction) -> Contradiction:
    """`lead` with the records of `more` after its own."""
    named = {(o.record, o.slot) for o in lead.others}
    return replace(lead, confidence="HIGH" if "HIGH" in (lead.confidence, more.confidence) else "LOW",
                   others=(*lead.others, *(o for o in more.others if (o.record, o.slot) not in named)),
                   mentions=tuple(dict.fromkeys((*lead.mentions, *more.mentions))))


# --------------------------------------------------------------------------- #
# One record again
# --------------------------------------------------------------------------- #

#: What a record is compared by: `("person", fold)` — it names the person; `("child", parent, child)` — it names the two
#: as parent and child; `("born", …)` and `("aged", …)` — it dates the birth, or states the age at death, of a child of
#: this name by a parent of that one.
Key = tuple[str, ...]


def keys_of(facts: Iterable[Assertion], folds: Mapping[str, str]) -> frozenset[Key]:
    """What one record is compared by. Two records share a key wherever a contradiction could stand between them."""
    held = tuple(facts)
    out: set[Key] = {("person", folds[a.subject.id]) for a in held if a.subject.id in folds}
    out |= {("child", folds[a.subject.id], folds[a.other.id]) for a in held if isinstance(a, ParentOf)
            and a.subject.id in folds and a.other.id in folds}
    compared = Record(tuple(_for_ages(AssertionSet(held).believed())))
    key_of = kin_identity()(compared)
    for kind, name in ((BornOn, "born"), (AgedYears, "aged")):
        for a in compared.of(kind):
            who = key_of(a.subject)
            if who is None:
                continue
            for link in compared.assertions:
                if isinstance(link, STATED_AGE_LINKS) and link.other == a.subject and not (isinstance(link, KinOf) and link.term):
                    kin = key_of(link.subject)
                    if kin is not None:
                        out.add((name, str(who[0]), str(kin[0])))
    return frozenset(out)


@dataclass(frozen=True)
class Scope:
    """What one record's change reaches: the records to read again, and whose findings to replace."""
    records: frozenset[str]
    owners: frozenset[str]

    def holds(self, owner: str) -> bool:
        """Whether a finding of `owner` is to be replaced by what the records of this scope say now."""
        return owner in self.owners


def scope(record: str, keys: Collection[Key], holding: Callable[[Collection[Key]], Mapping[str, Collection[Key]]]) -> Scope:
    """The records that must be read to reckon again everything `record` has a part in, and the owners of what is
    reckoned: `contradictions` of those records' facts, kept to those owners, is what the whole village would say.

    `keys` are the record's own — of a changed record, the ones it had and the ones it has. `holding` answers which
    records hold any of the keys it is given, and all the keys of each."""
    def people(among: Iterable[str]) -> list[Key]:
        return [("person", p) for p in among]

    named = {k[1] for k in keys if k[0] == "person"}
    read = dict(holding(people(named)))
    # A father is known by every name his records give him, so his children's patronymics hang on each of them.
    asked = named | {k[2] for held in (keys, *read.values()) for k in held if k[0] == "child" and k[1] in named}
    read.update(holding(people(asked - named)))
    parents = {k[1] for held in (keys, *read.values()) for k in held if k[0] == "child" and k[2] in asked}
    read.update(holding(people(parents - asked)))

    ages = holding([("aged", *k[1:]) for k in keys if k[0] == "born"])
    deaths = {record, *(r for r, held in ages.items() if any(k[0] == "aged" for k in held))}
    births = holding([("born", *k[1:]) for held in (keys, *ages.values()) for k in held if k[0] == "aged"])
    return Scope(records=frozenset({record, *read, *ages, *births}),
                 owners=frozenset({*(f"person:{p}" for p in asked), *(f"death:{r}" for r in deaths)}))
