"""Whose union of a household's roll a man of several wives keeps his name for.

A union a roll gives a man is labelled by his name alone (`<his names> rs<number> <year>`) and keyed `family-<n>`: one
label a man, which every pass over the household writes his family under. A man of two wives has two unions, so one of
them keeps that label and each other is labelled, and keyed, by both spouses (`family-<n>-<w>`), as the head's union
with a wife other than the one the roll pairs him with is.

Which wife keeps it is read off the record alone, never off what is folded: a wife's union must not change its key
because another's profile was folded.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from verso.ru.dsl.records.census import CensusMember


def wives_apart(members: list[CensusMember], profiles: Mapping[Any, object | None], head: CensusMember | None,
                head_wife: CensusMember | None) -> dict[int, frozenset[int]]:
    """Each man of several wives (his number) → the wives whose unions are labelled by both spouses. The head's own
    label stays with `head_wife`, the wife the roll pairs him with; another man's with the first of his wives the roll
    lists, before one a hidden row restores, before one another document names (`secondary_role`)."""
    from verso.ru.dsl.records.census import CensusRole
    by_number = {m.number: m for m in members}
    ranked: dict[int, dict[int, int]] = {}

    def wife(husband: int | None, number: int, rank: int) -> None:
        if husband is None or profiles.get(husband) is None or profiles.get(number) is None:
            return
        held = ranked.setdefault(husband, {})
        held[number] = min(rank, held.get(number, rank))

    for m in members:
        if m.role == CensusRole.WIFE:
            husband = m.ref_member if m.ref_member is not None else head.number if head is not None else None
            wife(husband, m.number, 2 if m.is_hidden() else 1)
        if m.role == CensusRole.DAUGHTER and m.is_hidden():
            wife(m.ref_member, m.number, 4)                     # a son-in-law's wife, a daughter by her role
        if m.is_hidden() and m.role in (None, CensusRole.HUSBAND):
            spouse = by_number.get(m.ref_member) if m.ref_member is not None else None
            if spouse is not None and not spouse.is_hidden():
                wife(m.number, spouse.number, 0)                # a restored ancestor names his wife by `ref_member`
        if m.secondary_ref_member is not None:
            if m.secondary_role == CensusRole.WIFE:
                wife(m.secondary_ref_member, m.number, 3)
            elif m.secondary_role == CensusRole.HUSBAND:
                wife(m.number, m.secondary_ref_member, 3)
    if head is not None and head_wife is not None:
        wife(head.number, head_wife.number, -1)
        for widow, son in widows_of_the_dead_son(members, head.number):
            if not any(m.role == CensusRole.WIFE and m.ref_member == son.number for m in members):
                wife(son.number, widow.number, 2)
    position = {m.number: i for i, m in enumerate(members)}
    return {husband: frozenset(sorted(held, key=lambda n: (held[n], position.get(n, 0)))[1:])
            for husband, held in ranked.items() if len(held) > 1}


def widows_of_the_dead_son(members: list[CensusMember], head: int) -> list[tuple[CensusMember, CensusMember]]:
    """The daughters-in-law (сноха) the roll refers to the head alone, each with his one dead son: a сноха is the wife
    of a son of the head, and with exactly one dead son she is his widow. None where the dead sons are several."""
    from verso.ru.dsl.records.census import CensusRole
    dead = [m for m in members if m.role == CensusRole.SON and m.departure_reason == "умер"
            and m.ref_member in (None, head)]  # i18n: content
    if len(dead) != 1:
        return []
    return [(m, dead[0]) for m in members if m.role == CensusRole.DAUGHTER_IN_LAW and m.ref_member in (None, head)]


def named_mother(member: CensusMember) -> int | None:
    """The number of the mother a child's row names beside the father (`secondary_role=SON/DAUGHTER`,
    `secondary_ref_member`), or None."""
    from verso.ru.dsl.records.census import CensusRole
    if member.secondary_role in (CensusRole.SON, CensusRole.DAUGHTER):
        return member.secondary_ref_member
    return None


def children_of_wife(members: list[CensusMember], father: int, wife: int,
                     head: CensusMember | None) -> list[CensusMember]:
    """The father's children whose rows name this wife their mother. A step-child of his who names her is not one:
    that child's union is his own parents'."""
    from verso.ru.dsl.records.census import CensusRole
    out = []
    for m in members:
        if named_mother(m) != wife:
            continue
        if m.parent_member is not None:
            of_father = m.parent_member == father
        else:
            named = m.ref_member if m.ref_member is not None else head.number if head is not None else None
            of_father = m.role in (CensusRole.SON, CensusRole.DAUGHTER) and named == father
        if of_father:
            out.append(m)
    return out
