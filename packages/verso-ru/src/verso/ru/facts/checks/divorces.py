"""An act of divorce against the weddings of the books — `check=divorce-claims`.

An act of divorce mints no profile, so no consolidation says who its two people are. The check places the COUPLE
instead, by both names at once: the husband's given name, patronymic and surname and the wife's given name and
patronymic, every one of them stated in the act and in the record of the wedding. A patronymic is compared by the
father it names («Егоровна» is «Георгиевна»). The wife's surname is not compared — an act writes her married or her
maiden one, a wedding the maiden. A couple with one of these missing on either side, or read with a «?», is not asked: a
name in part would be a guess.

Two questions, each a contradiction and neither a threshold:

**Another day.** The act names the day the two had married (`divorce(marriage_date=)`), and no record of their wedding
allows it. A record that dates the wedding by one calendar and an act by the other agree, before February 1918 and after
it: the Church went on counting by the old style. So do an act and a late registration's own day, which the act may name
in the wedding's place. An approximate date, of the act or of any record of the couple's wedding, leaves the question
unasked — but «about 1905», dissolved in 1915, is no answer for 1922. The act ends a wedding since the couple's previous
divorce; one that names the day of an older wedding of theirs — two acts of one divorce, or two couples of the same
names — is asked neither question.

**Another spouse.** Between the wedding and the divorce one of the two marries somebody else. Whose wedding that is, is
the consolidation's word and not a name's: the couple's own wedding is a record whose groom and bride it places, so the
other wedding is found by its person. The own wedding is the one the act's day allows, or any of theirs where it names
none. Nothing is asked without it, or while the act contradicts it (the first question comes first), or where the
consolidation places the couple's weddings on two men or two women — namesakes, or a fold not made yet. The other spouse
is another one by the given name or the patronymic, whichever both records state and state without a doubt; a surname
alone tells nobody apart — a bride's is her father's in one book and her first husband's in another.

A wedding of the same couple after the divorce is no finding of either: they may marry again.

`divorce(source_date_error=)` withdraws the day the act names, and the first question with it.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from math import inf
from typing import Literal

from verso.ru.church_calendar.julian import day_number
from verso.ru.facts.identity import Identity, IdentityKey, display_name
from verso.ru.facts.model import (
    AssertionSet, Citation, Dated, DivorcedOn, FactDate, MarriedOn, NameClaim, Persona, Record, SpouseOf, SurvivedUntil)
from verso.ru.gender import Gender
from verso.ru.naming.fathers import patronymic_keys

#: `date.toordinal()` of a day, plus this, is its Julian Day Number.
_ORDINAL_TO_JDN = 1721425

#: The husband's slot in an act of divorce and in the record of a wedding.
_ACT, _WEDDING = "husband", "groom"

Role = Literal["husband", "wife"]


@dataclass(frozen=True)
class DivorceFinding:
    """`kind` "other_day": the act names `married`, the record at `other` dates the couple's wedding `other_date`.
    `kind` "other_spouse": `role`'s wedding with `other_name` at `other`, on `other_date`, lies between `married` —
    the couple's wedding, as its record dates it — and the divorce."""
    kind: Literal["other_day", "other_spouse"]
    cite: Citation
    #: The husband's and the wife's display names, as the act writes them.
    names: tuple[str, str]
    married: FactDate
    divorced: FactDate
    other: Citation
    other_date: FactDate
    role: Role | None = None
    other_name: str | None = None
    #: Both kinds are contradictions between two records of people named in full.
    confidence: str = "HIGH"


@dataclass(frozen=True)
class DivorceClaims:
    findings: list[DivorceFinding]
    #: Acts of divorce read — dated, both spouses named —, and those of them whose couple's wedding is in the books.
    acts: int
    placed: int


@dataclass(frozen=True)
class _Couple:
    """A husband and a wife of one record: an act of divorce or a wedding."""
    record: Record
    cite: Citation
    husband: Persona
    wife: Persona
    #: What the record calls each of the two (`kin_identity`), and whom the consolidation places them on.
    his: IdentityKey | None
    hers: IdentityKey | None
    people: dict[Role, IdentityKey | None]

    def dated[D: Dated](self, kind: type[D]) -> D | None:
        """The couple's own claim of that kind: stated of each of the two, so the first is both's."""
        return next((a for a in self.record.of(kind) if a.subject in (self.husband, self.wife)), None)


def _couples(facts: AssertionSet, named: Identity, placed: Identity) -> tuple[list[_Couple], list[_Couple]]:
    """The acts of divorce and the weddings, each with its two people.

    Every couple of an entry, not its first: an act and a wedding of one file, numbered alike, are one `Record` (its
    provenance carries no kind).
    """
    acts: list[_Couple] = []
    weddings: list[_Couple] = []
    for record in facts.records():
        name_of, person_of = named(record), placed(record)
        for link in record.of(SpouseOf):
            if link.cite.locator not in (_ACT, _WEDDING):
                continue
            husband, wife = link.subject, link.other
            couple = _Couple(record, link.cite, husband, wife, his=_read(name_of(husband)), hers=_read(name_of(wife)),
                             people={"husband": person_of(husband), "wife": person_of(wife)})
            if link.cite.locator == _ACT and couple.dated(DivorcedOn) is not None:
                acts.append(couple)
            elif link.cite.locator == _WEDDING and couple.dated(MarriedOn) is not None:
                weddings.append(couple)
    return acts, weddings


def _read(key: IdentityKey | None) -> IdentityKey | None:
    """A `kin_identity` key without the parts read with a doubt («Лукина?», «?»): what is not read is not stated."""
    return tuple("" if part and "?" in part else part for part in key) if key is not None else None


def _in_full(key: IdentityKey | None, parts: int) -> bool:
    """Whether a key states its first `parts` components."""
    return key is not None and len(key) >= parts and all(key[:parts])


def _fathers(patronymic: str, gender: Gender) -> frozenset[str]:
    """The keys of the father a folded patronymic names, asked of the names table with the capital the fold took. None
    for one the table refuses: a workspace's ignored name is listed as its book spells it, which the fold does not keep."""
    try:
        return patronymic_keys(patronymic.capitalize(), gender)
    except ValueError:
        return frozenset()


def _one_name(a: IdentityKey, b: IdentityKey, gender: Gender) -> bool:
    """Whether two names can be one person's by the given name and the patronymic: a patronymic missing on either side
    is no difference, nor are two spellings of one father's name."""
    if a[0] != b[0]:
        return False
    one, other = a[1], b[1]
    return not one or not other or one == other or bool(_fathers(one, gender) & _fathers(other, gender))


def _one_couple(a: _Couple, b: _Couple) -> bool:
    if not (_in_full(a.his, 3) and _in_full(b.his, 3) and _in_full(a.hers, 2) and _in_full(b.hers, 2)):
        return False
    assert a.his is not None and b.his is not None and a.hers is not None and b.hers is not None
    return a.his[2] == b.his[2] and _one_name(a.his, b.his, Gender.MALE) and _one_name(a.hers, b.hers, Gender.FEMALE)


def _somebody_else(a: IdentityKey | None, b: IdentityKey | None, gender: Gender) -> bool:
    """Whether two names are of two people."""
    if not _in_full(a, 1) or not _in_full(b, 1):
        return False
    assert a is not None and b is not None
    return not _one_name(a, b, gender)


def _new_style(day: tuple[int, int, int]) -> int | None:
    """The Julian Day Number of a day the new style writes, or None for a day no month of it has."""
    try:
        return date(*day).toordinal() + _ORDINAL_TO_JDN
    except ValueError:
        return None


def _span(d: FactDate, count: Callable[[tuple[int, int, int]], int | None]) -> tuple[float, float] | None:
    """The first and the last day of a date as `count` numbers them, an open end infinite; None for a day no month has."""
    first = -inf if d.earliest is None else count(d.earliest)
    last = inf if d.latest is None else count(d.latest)
    if last is None and d.latest is not None:
        # The month alone, ended by the old style's calendar: February of 1900 has a 29th there and none by the new.
        last = count((*d.latest[:2], 28))
    return None if first is None or last is None else (first, last)


def _two_styles(old: FactDate, new: FactDate) -> bool:
    """Whether `old`, read by the old style, and `new`, read by the new one, can be one day."""
    a, b = _span(old, day_number), _span(new, _new_style)
    return a is not None and b is not None and a[0] <= b[1] and b[0] <= a[1]


def same_day(a: FactDate, b: FactDate) -> bool:
    """Whether two dates of one wedding can be one day, whichever of the two calendars each is written by."""
    return a.overlaps(b) or _two_styles(a, b) or _two_styles(b, a)


def _approximate(d: FactDate) -> bool:
    return d.circa or d.end_circa


def _apart(wedding: _Couple, named_day: FactDate) -> float:
    """How many days lie between the act's day and the nearest the record can be of; 31 April counts as the 28th."""
    def number(day: tuple[int, int, int]) -> int | None:
        return day_number(day) or day_number((*day[:2], 28))

    act = _span(named_day, number)
    spans = [_span(d, number) for d in _days(wedding)]
    return min((max(day[0] - act[1], act[0] - day[1], 0) for day in spans if day and act), default=inf)


def _allows(wedding: _Couple, named_day: FactDate) -> bool:
    """Whether a record of the wedding can be of the day the act names."""
    return any(_approximate(d) or same_day(named_day, d) for d in _days(wedding))


def _days(wedding: _Couple) -> Iterable[FactDate]:
    """Every day a later document may call the couple's wedding: the wedding's, and a late registration's own."""
    for kind in (MarriedOn, SurvivedUntil):
        claim = wedding.dated(kind)
        if claim is not None:
            yield claim.date


def _wed(wedding: _Couple) -> FactDate:
    claim = wedding.dated(MarriedOn)
    assert claim is not None
    return claim.date


def _divorced(act: _Couple) -> FactDate:
    claim = act.dated(DivorcedOn)
    assert claim is not None
    return claim.date


def _name(record: Record, who: Persona) -> str:
    claim = next((a for a in record.about(who) if isinstance(a, NameClaim) and a.given), None)
    return display_name(claim) if claim is not None else "?"


def _earlier_divorces(act: _Couple, acts: list[_Couple]) -> list[FactDate]:
    end = _divorced(act)
    return [_divorced(a) for a in acts if _one_couple(a, act) and _divorced(a).definitely_before(end)]


def _answers(wedding: _Couple, named_day: FactDate, earlier: list[FactDate]) -> bool:
    """Whether the act's day is this wedding's: one its record writes, or one an approximate record allows, unless a
    divorce of the couple's parts the two — «about 1905», dissolved in 1915, is not the day of 1922."""
    return any(same_day(named_day, d) for d in _days(wedding)) or (_allows(wedding, named_day) and not any(
        _wed(wedding).definitely_before(d) and d.definitely_before(named_day) for d in earlier))


def _another_spouse(act: _Couple, own: list[_Couple], role: Role,
                    by_person: dict[tuple[Role, IdentityKey], list[_Couple]]) -> list[_Couple]:
    """The weddings of the `role`'s person with somebody else, between the couple's own and the divorce."""
    opened, end = _wed(own[-1]), _divorced(act)
    people = {w.people[role] for w in own}
    person = next(iter(people))
    if len(people) != 1 or person is None or _approximate(opened):
        return []
    side: Role = "wife" if role == "husband" else "husband"
    spouses = {w.people[side] for w in own} - {None}
    out: list[_Couple] = []
    for other in by_person[role, person]:
        day = _wed(other)
        named_otherwise = (_somebody_else(other.hers, act.hers, Gender.FEMALE) if role == "husband"
                           else _somebody_else(other.his, act.his, Gender.MALE))
        if (named_otherwise and other.people[side] not in spouses and not _approximate(day)
                and opened.definitely_before(day) and day.definitely_before(end)):
            out.append(other)
    return out


def divorce_claims(facts: AssertionSet, *, named: Identity, placed: Identity) -> DivorceClaims:
    """Acts of divorce that a wedding of the books contradicts.

    `named` is the key a couple is matched by (`kin_identity`), `placed` the consolidation's bridge
    (`consolidated_identity`), which says whose another wedding is.
    """
    acts, weddings = _couples(facts, named, placed)
    by_person: dict[tuple[Role, IdentityKey], list[_Couple]] = {}
    for wedding in weddings:
        for role, person in wedding.people.items():
            if person is not None:
                by_person.setdefault((role, person), []).append(wedding)

    found: list[DivorceFinding] = []
    with_wedding = 0
    for act in acts:
        end = _divorced(act)
        # The couple's weddings the act can be ending, the latest last.
        theirs = sorted((w for w in weddings if _one_couple(w, act) and not end.definitely_before(_wed(w))),
                        key=lambda w: (_wed(w).sort_key, w.cite.sort_key))
        if not theirs:
            continue
        with_wedding += 1
        earlier = _earlier_divorces(act, acts)
        own = [w for w in theirs if not any(_wed(w).definitely_before(d) for d in earlier)]
        names = (_name(act.record, act.husband), _name(act.record, act.wife))
        claim = act.dated(MarriedOn)
        if claim is not None and not _approximate(claim.date):
            if own and not any(_answers(w, claim.date, earlier) for w in theirs):
                nearest = min(own, key=lambda w, day=claim.date: _apart(w, day))
                found.append(DivorceFinding(
                    kind="other_day", cite=act.cite, names=names, married=claim.date, divorced=end,
                    other=nearest.cite, other_date=_wed(nearest)))
            own = [w for w in own if _allows(w, claim.date)]
        if not own:
            continue
        roles: tuple[Role, ...] = ("husband", "wife")
        found += [DivorceFinding(kind="other_spouse", cite=act.cite, names=names, married=_wed(own[-1]), divorced=end,
                                 other=w.cite, other_date=_wed(w), role=role,
                                 other_name=_name(w.record, w.wife if role == "husband" else w.husband))
                  for role in roles for w in _another_spouse(act, own, role, by_person)]
    found.sort(key=lambda f: (f.cite.sort_key, f.kind, f.other.sort_key))
    return DivorceClaims(findings=found, acts=len(acts), placed=with_wedding)
