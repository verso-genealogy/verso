"""An act of divorce against the weddings of the books — `check=divorce-claims`.

An act of divorce mints no profile, so no consolidation says who its two people are. The check places the COUPLE
instead, by both names at once: the husband's given name, patronymic and surname and the wife's given name and
patronymic, every one of them stated in the act and in the record of the wedding. The wife's surname is not compared —
an act writes her married or her maiden one, a wedding the maiden. A couple with a patronymic or the husband's surname
missing on either side is not asked: a name alone would be a guess.

Two questions, each a contradiction and neither a threshold:

**Another day.** The act names the day the two had married (`divorce(marriage_date=)`), and no record of their wedding
allows it. A record that dates the wedding by one calendar and an act by the other agree: before February 1918 the
books are of the old style. So do an act and a late registration's own day, which the act may name in the wedding's
place. An approximate date asks nothing.

**Another spouse.** Between the wedding and the divorce one of the two marries somebody else. Whose wedding that is, is
the consolidation's word and not a name's: the couple's own wedding is a record whose groom and bride it places, so the
other wedding is found by its person. Without the couple's wedding in the books, or where the bridge refuses, nothing is
asked; nor is it of a spouse whose name in the other wedding may be the same one, a patronymic left out.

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

#: The last day the state counted by the old style, 31 January 1918, as that style writes it.
LAST_OLD_STYLE = (1918, 1, 31)

#: `date.toordinal()` of a day, plus this, is its Julian Day Number.
_ORDINAL_TO_JDN = 1721425

#: The husband's slot in an act of divorce and in the record of a wedding.
_ACT, _WEDDING = "husband", "groom"

Role = Literal["husband", "wife"]


@dataclass(frozen=True)
class DivorceFinding:
    """`kind` "other_day": the act names `married`, the record at `other` dates the couple's wedding `other_date`.
    `kind` "other_spouse": `role`'s wedding with `other_name` at `other`, on `other_date`, lies between `married` —
    the couple's wedding, as the act names it or its record dates it — and the divorce."""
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
    husband: Persona
    wife: Persona
    #: What the record calls each of the two (`kin_identity`), and whom the consolidation places them on.
    his: IdentityKey | None
    hers: IdentityKey | None
    people: dict[Role, IdentityKey | None]

    @property
    def cite(self) -> Citation:
        return next(a.cite for a in self.record.assertions if a.subject == self.husband)

    def dated[D: Dated](self, kind: type[D]) -> D | None:
        """The couple's own claim of that kind: stated of each of the two, so the first is both's."""
        return next((a for a in self.record.of(kind) if a.subject in (self.husband, self.wife)), None)


def _couples(facts: AssertionSet, named: Identity, placed: Identity) -> tuple[list[_Couple], list[_Couple]]:
    """The acts of divorce and the weddings, each with its two people."""
    acts: list[_Couple] = []
    weddings: list[_Couple] = []
    for record in facts.records():
        pair = next(((a.subject, a.other) for a in record.of(SpouseOf) if a.cite.locator in (_ACT, _WEDDING)), None)
        if pair is None:
            continue
        name_of, person_of = named(record), placed(record)
        couple = _Couple(record, *pair, his=name_of(pair[0]), hers=name_of(pair[1]),
                         people={"husband": person_of(pair[0]), "wife": person_of(pair[1])})
        if couple.cite.locator == _ACT and couple.dated(DivorcedOn) is not None:
            acts.append(couple)
        elif couple.cite.locator == _WEDDING and couple.dated(MarriedOn) is not None:
            weddings.append(couple)
    return acts, weddings


def _in_full(key: IdentityKey | None, parts: int) -> bool:
    """Whether a `kin_identity` key states its first `parts` components."""
    return key is not None and len(key) >= parts and all(key[:parts])


def _one_couple(a: _Couple, b: _Couple) -> bool:
    if not (_in_full(a.his, 3) and _in_full(b.his, 3) and _in_full(a.hers, 2) and _in_full(b.hers, 2)):
        return False
    assert a.his is not None and b.his is not None and a.hers is not None and b.hers is not None
    return kin_matches(a.his, b.his) and kin_matches(a.hers[:2], b.hers[:2])


def _somebody_else(a: IdentityKey | None, b: IdentityKey | None) -> bool:
    """Whether two names are of two people: a part missing on either side is no difference, nor is a name nobody read."""
    return a is not None and b is not None and not kin_matches(a[:2], b[:2])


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
    if old.latest is None or old.latest > LAST_OLD_STYLE:
        return False
    first, last = day_number(old.earliest), day_number(old.latest)
    new_first, new_last = _new_style(new.earliest), _new_style(new.latest)
    if first is None or last is None or new_first is None or new_last is None:
        return False
    return first <= new_last and new_first <= last


def same_day(a: FactDate, b: FactDate) -> bool:
    """Whether two dates of one wedding can be one day, whichever of the two calendars each is written by."""
    return a.overlaps(b) or _two_styles(a, b) or _two_styles(b, a)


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


def _other_spouses(own: list[_Couple],
                   by_person: dict[tuple[Role, IdentityKey], list[_Couple]]) -> list[tuple[Role, _Couple]]:
    """The weddings of either of the two with somebody the consolidation does not place on their spouse."""
    out: list[tuple[Role, _Couple]] = []
    sides: tuple[tuple[Role, Role], ...] = (("husband", "wife"), ("wife", "husband"))
    for role, side in sides:
        mine = dict.fromkeys(p for w in own if (p := w.people[role]) is not None)
        spouses = {p for w in own if (p := w.people[side]) is not None}
        for person in mine:
            out.extend((role, w) for w in by_person[role, person] if w.people[side] not in spouses)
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
        named_day = claim.date if claim is not None and not claim.date.circa else None
        if named_day is not None and not any(same_day(named_day, d) for w in own for d in _days(w)):
            found.append(DivorceFinding(
                kind="other_day", cite=act.cite, names=names, married=named_day, divorced=end,
                other=own[-1].cite, other_date=_wed(own[-1])))
        married = named_day or _wed(own[-1])
        found += [DivorceFinding(kind="other_spouse", cite=act.cite, names=names, married=married, divorced=end,
                                 other=w.cite, other_date=_wed(w), role=role,
                                 other_name=_name(w.record, w.wife if role == "husband" else w.husband))
                  for role, w in _other_spouses(own, by_person)
                  if (_somebody_else(w.hers, act.hers) if role == "husband" else _somebody_else(w.his, act.his))
                  and married.definitely_before(_wed(w)) and _wed(w).definitely_before(end)]
    found.sort(key=lambda f: (f.cite.sort_key, f.kind, f.other.sort_key))
    return DivorceClaims(findings=found, acts=len(acts), placed=with_wedding)
