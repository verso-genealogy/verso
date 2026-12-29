"""Which of a man's wives in a household's roll keeps his own label for her union.

A union a roll gives a man is labelled by his name alone (`<his names> rs<number> <year>`) and keyed `family-<n>`: one
label a man, which every pass over the household writes his family under. A man of two wives has two unions, so one of
them keeps that label and each other is labelled, and keyed, by both spouses (`family-<n>-<w>`), as the head's union
with a wife other than the one the roll pairs him with is.

Which wife keeps it is read off the record alone, but for the head's: a wife's union does not change its key because
another's profile was folded.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from verso.ru.targets.geni.translator.census_resolvers import _resolve_parent_ref

if TYPE_CHECKING:
    from verso.ru.dsl.records.census import CensusMember


class HouseholdWives:
    """The couples a household's passes write a union for, by the husband's number."""

    def __init__(self, members: list[CensusMember], profiles: Mapping[Any, object | None],
                 head: CensusMember | None, head_wife: CensusMember | None) -> None:
        self._members = members
        self._head = head
        self._wives = _ordered(members, profiles, head, head_wife)
        self.children_apart: frozenset[int] = frozenset(
            c.number for husband, wives in self._wives.items() for wife in wives[1:]
            for c in self.children(husband, wife))
        """The children whose rows name a wife apart their mother: they are in her union, and no pass over their
        father's children takes them."""

    def apart(self, husband: int, wife: int) -> bool:
        """Whether this wife's union is labelled by both spouses: the husband's own label is another's."""
        return wife in self._wives.get(husband, ())[1:]

    def none_but(self, husband: int, wife: int) -> bool:
        """Whether the roll gives this man no wife, or gives him this one."""
        wives = self._wives.get(husband)
        return wives is None or wife in wives

    def namesake(self, husband: int, wife: int) -> bool:
        """Whether an earlier wife of his whose union is labelled by both spouses bears the same names as this one."""
        names = {m.number: m.person and (m.person.name_modern, m.person.patr_modern, m.person.last_name_modern)
                 for m in self._members}
        wives = self._wives.get(husband, ())[1:]
        return wife in wives and names[wife] in [names[w] for w in wives[:wives.index(wife)]]

    def children(self, husband: int, wife: int) -> list[CensusMember]:
        """The husband's children whose rows name this wife their mother (`secondary_role=SON/DAUGHTER`,
        `secondary_ref_member`). A step-child of his who names her is not one, nor a foster child."""
        return [m for m in self._members if named_mother(m) == wife and named_father(m, self._head) == husband]

    def of_his_wife(self, child: CensusMember) -> bool:
        """Whether the mother the child's row names is a wife the roll gives his father."""
        father = named_father(child, self._head)
        return father is not None and named_mother(child) in self._wives.get(father, ())


def _ordered(members: list[CensusMember], profiles: Mapping[Any, object | None], head: CensusMember | None,
             head_wife: CensusMember | None) -> dict[int, tuple[int, ...]]:
    """Each husband's wives, the one his own label stays with first. The head's stays with `head_wife`, the wife the
    roll pairs him with; another man's with the first the roll lists, before one a hidden row restores, before one
    another document names (`secondary_role`). Only a couple whose union a pass writes is counted: a wife no union is
    written for must not hold the label."""
    from verso.ru.dsl.records.census import CensusRole
    by_number = {m.number: m for m in members}
    ranked: dict[int, dict[int, int]] = {}

    def couple(husband: int | None, wife: int | None, rank: int, *, hidden: bool = False) -> None:
        # A hidden man's label without a record number is the household's and his own: `hidden` where a pass writes it.
        man = by_number.get(husband) if husband is not None else None
        if man is None or wife is None or profiles.get(man.number) is None or profiles.get(wife) is None:
            return
        if man.record_number is None and not (hidden and man.is_hidden()):
            return
        held = ranked.setdefault(man.number, {})
        held[wife] = min(rank, held.get(wife, rank))

    for m in members:
        if m.role == CensusRole.WIFE:
            husband = m.ref_member if m.ref_member is not None else head.number if head is not None else None
            couple(husband, m.number, 2 if m.is_hidden() else 1)
        # A son-in-law's wife is a daughter by her role; a hidden daughter of his own is not his wife.
        if m.role == CensusRole.DAUGHTER and m.is_hidden() and head_wife is None and m.ref_member in by_number:
            if (m.parent_member not in (None, m.ref_member)
                    or by_number[m.ref_member].role == CensusRole.SON_IN_LAW):
                couple(m.ref_member, m.number, 4)
        if m.secondary_ref_member is not None:
            if m.secondary_role == CensusRole.WIFE:
                couple(m.secondary_ref_member, m.number, 3, hidden=True)
            elif m.secondary_role == CensusRole.HUSBAND:
                couple(m.number, m.secondary_ref_member, 3, hidden=True)
    if head is not None and head_wife is not None:
        ranked.setdefault(head.number, {})[head_wife.number] = -1
        widow, son = widow_of_the_dead_son(members, head.number) or (None, None)
        if widow is not None and son is not None and not any(
                m.role == CensusRole.WIFE and m.ref_member == son.number for m in members):
            couple(son.number, widow.number, 2)
    for m in members:                                   # a restored man names his wife by `ref_member`
        if not m.is_hidden() or m.role not in (None, CensusRole.HUSBAND) or m.ref_member not in by_number:
            continue
        if by_number[m.ref_member].is_hidden() or (head_wife is None and any(
                x.ref_member == m.number and (x.role == CensusRole.WIFE
                                              or (x.role == CensusRole.DAUGHTER and x.is_hidden())) for x in members)):
            continue
        others = set(ranked.get(m.number, ())) - {m.ref_member}
        if any(_resolve_parent_ref(c, by_number) == m.number and named_mother(c) not in others for c in members):
            couple(m.number, m.ref_member, 0, hidden=True)
    position = {m.number: i for i, m in enumerate(members)}
    return {husband: tuple(sorted(held, key=lambda n: (held[n], position.get(n, 0))))
            for husband, held in ranked.items()}


def widow_of_the_dead_son(members: list[CensusMember], head: int) -> tuple[CensusMember, CensusMember] | None:
    """The first daughter-in-law (сноха) the roll refers to the head alone, and his one dead son: a сноха is the wife
    of a son of the head, and with exactly one dead son she is his widow. None where the dead sons are several. A SON
    whose `ref_member` names another member is that member's, not the head's."""
    from verso.ru.dsl.records.census import CensusRole
    dead = [m for m in members if m.role == CensusRole.SON and m.ref_member in (None, head)
            and m.departure_reason == "умер"]  # i18n: content
    widow = next((m for m in members if m.role == CensusRole.DAUGHTER_IN_LAW and m.ref_member in (None, head)), None)
    return (widow, dead[0]) if widow is not None and len(dead) == 1 else None


def named_mother(member: CensusMember) -> int | None:
    """The number of the mother a child's row names beside the father (`secondary_role=SON/DAUGHTER`,
    `secondary_ref_member`), or None."""
    from verso.ru.dsl.records.census import CensusRole
    if member.secondary_role in (CensusRole.SON, CensusRole.DAUGHTER):
        return member.secondary_ref_member
    return None


def named_father(child: CensusMember, head: CensusMember | None) -> int | None:
    """The number of the member a row makes the child's own father by: `parent_member`, else a son's or a daughter's
    `ref_member`, the head where it names none."""
    from verso.ru.dsl.records.census import _FOSTER_ROLES, CensusRole
    if child.role in _FOSTER_ROLES:
        return None
    if child.parent_member is not None:
        return child.parent_member
    if child.role not in (CensusRole.SON, CensusRole.DAUGHTER):
        return None
    return child.ref_member if child.ref_member is not None else head.number if head is not None else None
