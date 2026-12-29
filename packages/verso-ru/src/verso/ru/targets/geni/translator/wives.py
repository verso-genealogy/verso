"""The unions of a roll's man of two wives: each wife her own, each child in one.

Every pass over a household writes a man's family under one label a man (`<his names> rs<number> <year>`, the key
`family-<n>`), so the unions a man of two wives has with each would be one: the first pass to write names the wife,
and her children and the other's stand together. `share_out` takes the household's unions once all of them are built
and gives each of his wives hers. One of them keeps his own label; the others are labelled, and keyed, by both spouses
(`family-<n>-<w>`), as the head's union with a wife other than the one the roll pairs him with is.

The head's own unions are the head's passes' (`generator`), and a man of one wife is untouched.
"""
from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from verso.core.targets.geni.union import GeniUnion
from verso.ru.targets.geni.translator.provenance import UnionSource

if TYPE_CHECKING:
    from verso.ru.dsl.records.census import CensusMember


@dataclass(frozen=True)
class HouseholdUnion:
    """A union one pass over a household built, and whether it goes to the folds (`consolidated_unions.tf`). `apart`
    is the same union labelled and keyed by both spouses, where the man's own label is another wife's."""
    union: GeniUnion
    is_consolidated: bool
    apart: GeniUnion | None = None


def share_out(built: list[HouseholdUnion], household: Any, profiles: Mapping[int, Any], head: CensusMember | None, *,
              canonical: Callable[[str], str], folded: Callable[[str], bool],
              label: Callable[[CensusMember, CensusMember, str], str]) -> list[HouseholdUnion]:
    """The household's unions as they were built, a man of two wives having one a wife.

    A child is in the union of the mother the row names (`secondary_role=SON/DAUGHTER`, `secondary_ref_member`), or of
    the wife a pass writes the child with alone, the head's `MOTHER`; one who names none, or names a woman no union is with, and a foster child are in the union that keeps the man's own
    label. That union is the wife's the roll lists first, before one a hidden row restores, before one named his by
    `secondary_role` alone (`_wives`): which it is does not depend on what is folded. `label(man, wife, mark)` is the label of a
    couple, `mark` telling two couples of the same names apart."""
    members: list[CensusMember] = household.members
    named = {m.number: canonical(p.res_name) for m in members if (p := profiles.get(m.number)) is not None}
    born_to = {named[m.number]: mother for m in members
               if m.number in named and (mother := named_mother(m)) is not None}
    labels = {b.union.res_name for b in built}
    out = [[b] for b in built]
    for man in members:
        if man.number not in named or (head is not None and man.number == head.number):
            continue
        own = [i for i, b in enumerate(built) if _family_of(b.union) == man.number]
        wives = [w for w in _wives(man, members) if w.number in named]
        at = {w.number: i for w in reversed(wives) for i in reversed(own) if built[i].union.partner_2 == named[w.number]}
        wives = [w for w in wives if w.number in at]
        if len(wives) < 2:
            continue
        kept, *others = wives
        children = {c for i in own for c in built[i].union.children} - {named[w.number] for w in wives}
        children |= {named[m.number] for m in members if m.number in named and _born_to(m, man)
                     and named_mother(m) in at}         # no pass writes a child under a wife its row names, another's
        fostered = {c for i in own for c in built[i].union.foster_children}
        alone = {w.number: [i for i, b in enumerate(built) if _family_of(b.union) == w.number and b.union.partner_2 is None]
                 for w in wives}                        # the head's mother, whose row gives her a union with him
        mothers = {c: w for w, at_her in alone.items() for i in at_her for c in built[i].union.children} | born_to
        theirs = {w.number: {c for c in children if mothers.get(c) == w.number} for w in others}
        theirs[kept.number] = children.difference(*theirs.values())
        for i in own:
            out[i] = []
        for w in wives:                                 # her union with no husband holds no child of the other's
            for i in alone[w.number]:
                union = built[i].union
                union.children -= children - theirs[w.number]
                if not union.children and not union.foster_children:
                    out[i] = []
        for w in wives:
            union = copy.copy(built[at[w.number]].union)
            union.key_sources = tuple(s for i in own if built[i].union.partner_2 == named[w.number]
                                      for s in built[i].union.key_sources)
            union.children = theirs[w.number]
            union.foster_children = fostered if w is kept else set()
            apart = None
            if w is not kept:
                apart = copy.copy(union)
                apart.res_name = label(man, w, "")
                if apart.res_name in labels:
                    apart.res_name = label(man, w, f"-{w.number}")
                labels.add(apart.res_name)
                apart.key_sources = (UnionSource(household, f"family-{man.number}-{w.number}"),)
            people = {named[man.number], named[w.number]} | union.children | union.foster_children
            is_folded = any(folded(p.res_name) for n, p in profiles.items() if named.get(n) in people)
            if w is not kept:
                out[at[w.number]].append(HouseholdUnion(union, is_folded, apart))
                continue
            # The one that keeps his label comes where the passes first wrote it, before the others, and after his own
            # with no wife where they wrote that first: a fold looks a union up by its partners, the man first, and
            # would take one whose man it does not know for his wife's with no husband.
            if built[own[0]].union.partner_2 is None:
                his = copy.copy(union)
                his.partner_2, his.key_sources = None, built[own[0]].union.key_sources
                out[own[0]].append(HouseholdUnion(his, is_folded))
            out[own[0]].append(HouseholdUnion(union, is_folded))
        # And hers with no husband after theirs, for the same reason, where he is her children's father: a fold would
        # make a stepfather of them their father.
        for w in wives:
            couple = own[0] if w is kept else at[w.number]
            for i in alone[w.number]:
                if i < couple and built[i].union.children & theirs[w.number]:
                    out[couple] += out[i]
                    out[i] = []
    shared = [b for at_one in out for b in at_one]
    return shared if head is None else _without_children_of_others(shared, head)


def _without_children_of_others(unions: list[HouseholdUnion], head: CensusMember) -> list[HouseholdUnion]:
    """Take out of the head's union with a woman (`family-<head>-<w>`) the children of another man she has a union with:
    a row that names her their mother names no wife of the head's. A union left with none goes."""
    left = []
    for b in unions:
        if (_role(b.union) or "").startswith(f"family-{head.number}-"):
            others = [o.union for o in unions if o.union.partner_1 != b.union.partner_1]
            hers = {u.partner_1 for u in others if u.partner_2 == b.union.partner_2}
            theirs = {c for u in others if u.partner_1 in hers for c in u.children}
            if b.union.children & theirs:
                b.union.children -= theirs
                if not b.union.children:
                    continue
        left.append(b)
    return left


def _role(union: GeniUnion) -> str | None:
    """The kind a union's sources name it by, or None where they name several."""
    roles = {s.role for s in union.key_sources if isinstance(s, UnionSource)}
    return roles.pop() if len(roles) == 1 else None


def _family_of(union: GeniUnion) -> int | None:
    """The number of the member whose own label the union takes (`family-<n>`), or None."""
    number = (_role(union) or "").removeprefix("family-")
    return int(number) if number.isdigit() else None


def _wives(man: CensusMember, members: list[CensusMember]) -> list[CensusMember]:
    """The wives the roll's rows give a man, the one his own label stays with first. A wife a pass only infers — the
    dead son's widow among the daughters-in-law, the woman a hidden kinsman's row refers to (`_kin`) — is not one."""
    from verso.ru.gender import Gender
    from verso.ru.dsl.records.census import CensusRole
    ranked: dict[int, int] = {}
    for m in members:
        if (man.is_hidden() and man.ref_member == m.number and m.person.gender == Gender.FEMALE
                and not _kin(man, m)):
            ranked[m.number] = 0                        # the row that restores a man names his wife
        elif m.role == CensusRole.WIFE and m.ref_member == man.number:
            ranked[m.number] = 2 if m.is_hidden() else 1
        elif ((m.secondary_role == CensusRole.WIFE and m.secondary_ref_member == man.number)
                or (man.secondary_role == CensusRole.HUSBAND and man.secondary_ref_member == m.number)):
            # The head's mother comes before his stepmother.
            ranked[m.number] = -1 if (man.role, m.role) == (CensusRole.FATHER, CensusRole.MOTHER) else 3
    for m in members:
        # A son-in-law's wife may be written the head's hidden daughter who refers to him: her parent is another.
        if (m.role == CensusRole.DAUGHTER and m.is_hidden() and m.ref_member == man.number
                and m.parent_member not in (None, man.number) and named_mother(m) not in ranked):
            ranked.setdefault(m.number, 4)
    return sorted((m for m in members if m.number in ranked), key=lambda m: ranked[m.number])


def _kin(man: CensusMember, woman: CensusMember) -> bool:
    """Whether a restored man's `ref_member` says whose kinsman he is, not whose husband: she is his daughter or
    another's wife, or his role (father, brother, grandson) is one a man has to the head, a sister or a daughter."""
    from verso.ru.dsl.records.census import CensusRole
    if woman.parent_member == man.number or (woman.role == CensusRole.WIFE and woman.ref_member != man.number):
        return True
    if man.role in (None, CensusRole.HUSBAND):
        return False
    return (woman.role in (CensusRole.HEAD, CensusRole.SISTER)
            or (woman.role == CensusRole.DAUGHTER and man.role != CensusRole.SON_IN_LAW))


def named_mother(member: CensusMember) -> int | None:
    """The number of the mother a child's row names beside the father (`secondary_role=SON/DAUGHTER`,
    `secondary_ref_member`), or None."""
    from verso.ru.dsl.records.census import CensusRole
    if member.secondary_role in (CensusRole.SON, CensusRole.DAUGHTER):
        return member.secondary_ref_member
    return None


def _born_to(child: CensusMember, man: CensusMember) -> bool:
    """Whether the child's row makes him its own father: by `parent_member`, else by a son's or a daughter's
    `ref_member`."""
    from verso.ru.dsl.records.census import _FOSTER_ROLES, CensusRole
    if child.role in _FOSTER_ROLES or child.number == man.number:
        return False
    if child.parent_member is not None:
        return child.parent_member == man.number
    return child.role in (CensusRole.SON, CensusRole.DAUGHTER) and child.ref_member == man.number
