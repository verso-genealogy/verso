"""An act of divorce against the weddings of the books — `check=divorce-claims`.

An act of divorce mints no profile, so no consolidation says who its two people are. The check places the COUPLE
instead, by both names at once: the husband's given name, patronymic and surname and the wife's given name and
patronymic, every one of them stated in the act and in the record of the wedding. The wife's surname is not compared —
an act writes her married or her maiden one, a wedding the maiden. A couple with one of these missing on either side, or
read with a «?», is not asked: a name in part would be a guess.

Two questions, each a contradiction and neither a threshold:

**Another day.** The act names the day the two had married (`divorce(marriage_date=)`), and no record of their wedding
allows it. A record that dates the wedding by one calendar and an act by the other agree, before February 1918 and after
it: the Church went on counting by the old style. So do an act and a late registration's own day, which the act may name
in the wedding's place. An approximate date, on either side, contradicts nothing.

**Another spouse.** Between the wedding and the divorce one of the two marries somebody else. Whose wedding that is, is
the consolidation's word and not a name's: the couple's own wedding is a record whose groom and bride it places, so the
other wedding is found by its person. The own wedding is the one the act's day allows, or any of theirs where it names
none. Nothing is asked without it, or while the act contradicts it (the first question comes first), or where the
consolidation places the couple's weddings on two men or two women — namesakes, or a fold not made yet; nor is it of a
spouse whose name in the other wedding may be the same one, a patronymic left out or doubtful.

A wedding of the same couple after the divorce is no finding of either: they may marry again. The weddings an act is
weighed against are those since the couple's previous divorce.

`divorce(source_date_error=)` withdraws the day the act names, and the first question with it.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from verso.ru.church_calendar.julian import day_number
from verso.ru.facts.identity import Identity, IdentityKey, display_name, kin_matches
from verso.ru.facts.model import (
    AssertionSet, Citation, Dated, DivorcedOn, FactDate, MarriedOn, NameClaim, Persona, Record, SpouseOf, SurvivedUntil)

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
    #: Acts of divorce read, and those of them whose couple's wedding is in the books.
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


def _one_couple(a: _Couple, b: _Couple) -> bool:
    if not (_in_full(a.his, 3) and _in_full(b.his, 3) and _in_full(a.hers, 2) and _in_full(b.hers, 2)):
        return False
    assert a.his is not None and b.his is not None and a.hers is not None and b.hers is not None
    return kin_matches(a.his, b.his) and kin_matches(a.hers[:2], b.hers[:2])


def _somebody_else(a: IdentityKey | None, b: IdentityKey | None) -> bool:
    """Whether two names are of two people: a part missing on either side is no difference."""
    if not _in_full(a, 1) or not _in_full(b, 1):
        return False
    assert a is not None and b is not None
    return not kin_matches(a[:2], b[:2])


def _new_style(day: tuple[int, int, int] | None) -> int | None:
    """The Julian Day Number of a day the new style writes; None for an open end or a day no month has."""
    if day is None:
        return None
    try:
        return date(*day).toordinal() + _ORDINAL_TO_JDN
    except ValueError:
        return None


def _two_styles(old: FactDate, new: FactDate) -> bool:
    """Whether `old`, read by the old style, and `new`, read by the new one, can be one day."""
    first, last = day_number(old.earliest), day_number(old.latest)
    new_first, new_last = _new_style(new.earliest), _new_style(new.latest)
    if first is None or last is None or new_first is None or new_last is None:
        return False
    return first <= new_last and new_first <= last


def same_day(a: FactDate, b: FactDate) -> bool:
    """Whether two dates of one wedding can be one day, whichever of the two calendars each is written by."""
    return a.overlaps(b) or _two_styles(a, b) or _two_styles(b, a)


def _approximate(d: FactDate) -> bool:
    return d.circa or d.end_circa


def _apart(a: FactDate, b: FactDate) -> int:
    """How many days lie between two dates, each taken at its middle: which record is nearest, and nothing finer."""
    return abs((day_number(a.midpoint) or 0) - (day_number(b.midpoint) or 0))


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


def _own_weddings(act: _Couple, acts: list[_Couple], weddings: list[_Couple]) -> list[_Couple]:
    """The weddings the act can be ending, the latest last: this couple's, not after the divorce and not before
    their previous one."""
    end = _divorced(act)
    earlier = [_divorced(a) for a in acts
               if a is not act and _one_couple(a, act) and _divorced(a).definitely_before(end)]
    return sorted((w for w in weddings
                   if _one_couple(w, act) and not end.definitely_before(_wed(w))
                   and not any(_wed(w).definitely_before(d) for d in earlier)),
                  key=lambda w: (_wed(w).sort_key, w.cite.sort_key))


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
        named_otherwise = (_somebody_else(other.hers, act.hers) if role == "husband"
                           else _somebody_else(other.his, act.his))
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
        own = _own_weddings(act, acts, weddings)
        if not own:
            continue
        with_wedding += 1
        end = _divorced(act)
        names = (_name(act.record, act.husband), _name(act.record, act.wife))
        claim = act.dated(MarriedOn)
        if claim is not None and not _approximate(claim.date):
            allowed = [w for w in own if _allows(w, claim.date)]
            if not allowed:
                nearest = min(own, key=lambda w, day=claim.date: _apart(day, _wed(w)))
                found.append(DivorceFinding(
                    kind="other_day", cite=act.cite, names=names, married=claim.date, divorced=end,
                    other=nearest.cite, other_date=_wed(nearest)))
                continue
            own = allowed
        roles: tuple[Role, ...] = ("husband", "wife")
        found += [DivorceFinding(kind="other_spouse", cite=act.cite, names=names, married=_wed(own[-1]), divorced=end,
                                 other=w.cite, other_date=_wed(w), role=role,
                                 other_name=_name(w.record, w.wife if role == "husband" else w.husband))
                  for role in roles for w in _another_spouse(act, own, role, by_person)]
    found.sort(key=lambda f: (f.cite.sort_key, f.kind, f.other.sort_key))
    return DivorceClaims(findings=found, acts=len(acts), placed=with_wedding)
