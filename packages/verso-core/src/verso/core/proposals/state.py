"""How a proposal stands against its record as it is now: one rule for the command line and for a server, which reads
nothing from disk.

Of each field: it holds the offered value, or what it held when the proposal was made, or something else.

    waiting   a field still holds what it held, and that value was not refused
    kept      fields still hold what they held, and each offered value was refused
    taken     every field holds the offered value
    changed   no field holds what it held, and one holds something else
    absent    the record is not there, or another person stands in the slot

A single role (a father, a bride) is not checked for who stands in it: `was` is enough, and a corrected given name
must not put out a proposal about the patronymic. A numbered slot (a godparent, a member of a household) is a number,
not a person, so the proposal follows its person — by the name parts it does not touch itself (`_slot`).
"""
from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from verso.core.proposals.spec import PARTS, Kept, Proposal, Set, Who, at_slot, place

WAITING = "waiting"
KEPT = "kept"
TAKEN = "taken"
CHANGED = "changed"
ABSENT = "absent"
STATES = (WAITING, KEPT, TAKEN, CHANGED, ABSENT)


@dataclass(frozen=True)
class Standing:
    """The state; the fields that wait, their paths in the slot the person stands in now; that slot (None of the
    record itself, of a single role, of an absent one); and the proposal's comment, where it still stands."""
    state: str
    waiting: tuple[Set, ...] = ()
    slot: int | None = None
    comment: tuple[str, str] | None = None


class Held(Protocol):
    """A record as it stands."""

    def value(self, path: str) -> str | None:
        """What the page shows as standing at `path`: the written value, else the book's default; None for nothing.
        A hint worked out from other people is nothing."""
        ...

    def slots(self, role: str) -> Sequence[tuple[int, Who]]:
        """The people of a numbered role, or a group's items, by the number a path names them by."""
        ...

    def plain(self, path: str, text: str) -> str:
        """`text` as it is compared at `path`: two spellings of one age are one."""
        ...


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip()


def _plain(held: Held, path: str, text: str | None) -> str:
    said = _nfc(text or "")
    return held.plain(path, said) if said else ""


def _score(theirs: Who, who: Who, parts: Sequence[str]) -> int:
    return sum(_nfc(getattr(theirs, part)) == _nfc(getattr(who, part)) for part in parts)


def _part(path: str) -> str:
    """The name part a path is the reading of; "" for any other field."""
    return place(path).field.rpartition("/")[2].removesuffix(".original") if path.endswith(".original") else ""


def _slot(p: Proposal, held: Held) -> tuple[int | None, bool]:
    """The slot the proposal's person stands in now, and whether they stand at all.

    They are known by the parts of the name written in `who` that the proposal does not change: the slots where the
    most of them agree, one at least. Of several, those written with no part more than `who` has are nearer (a grandson
    «Иванъ» is not his grandfather «Иванъ Петровъ»); of these, brothers in a proposal about a given name, those where
    the name's own fields still hold `was` or the offered value; then the one with the source's number (a member's),
    then the slot the proposal names; then the only one there is. Members numbered anew and a name corrected by hand
    can look the same — a brother where they stood, a namesake beside them —, and nothing here tells which it was.

    With no part to go by, every field must hold either its `was` or its offered value. A member who does not stand so
    where they stood is the only one named exactly as `who` elsewhere, or else the one of the same place and number."""
    at = place(p.sets[0].path)
    if at.role is None or at.slot is None:
        return None, True
    slots = dict(held.slots(at.role))
    who = p.who or Who("", "", "")
    names = [s for s in p.sets if _part(s.path) in PARTS]
    touched = {_part(s.path) for s in names}
    parts = [part for part in PARTS if _nfc(getattr(who, part)) and part not in touched]

    def fits(slot: int, sets: Sequence[Set]) -> bool:
        for s in sets:
            path = at_slot(s.path, slot)
            now = _plain(held, path, held.value(path))
            if now not in (_plain(held, path, s.was), _plain(held, path, s.value)):
                return False
        return True

    def same(slot: int) -> bool:
        """Whether the parts the proposal leaves alone are written there as in `who`, the unwritten ones too."""
        whole = [part for part in PARTS if part not in touched]
        return _score(slots[slot], who, whole) == len(whole)

    numbered = [n for n, theirs in slots.items() if who.number is not None and theirs.number == who.number]
    if not parts:
        fit = [n for n in slots if fits(n, p.sets)]
        alike = [n for n, theirs in slots.items() if _score(theirs, who, PARTS) == len(PARTS)]
        if who.number is None:
            return (at.slot, True) if at.slot in fit else (None, False)
        for found in ([n for n in numbered if n in fit and same(n)], [n for n in fit if n == at.slot and same(n)],
                      alike, [n for n in numbered if n in fit], [n for n in fit if n == at.slot]):
            if len(found) == 1:
                return found[0], True
        return (at.slot, True) if numbered == [at.slot] else (None, False)
    scores = {n: _score(theirs, who, parts) for n, theirs in slots.items()}
    best = max(scores.values(), default=0)
    if not best:
        return None, False
    likely = [n for n, score in scores.items() if score == best]
    near = [n for n in likely if same(n)] or likely
    near = [n for n in near if fits(n, names)] or near
    for narrower in ([n for n in near if n in numbered], [n for n in near if n == at.slot], near):
        if len(narrower) == 1:
            return narrower[0], True
    return None, False


def _same_person(a: Who | None, b: Who | None) -> bool:
    if a is None or b is None or not any(getattr(a, part) for part in PARTS):
        return False
    if a.number is not None and b.number is not None and a.number != b.number:
        return False
    return _score(a, b, PARTS) == len(PARTS)


def _refused(p: Proposal, s: Set, now: str, held: Held, kept: Sequence[Kept]) -> bool:
    """Whether the owner refused this value of this field: of the same slot, whoever stands there, or of the same
    person in another one. A needless silence is cheaper here than a question asked twice."""
    here = place(now)
    for k in kept:
        there = place(k.path)
        if k.gone or (there.role, there.field) != (here.role, here.field):
            continue
        if _plain(held, now, k.value) != _plain(held, now, s.value):
            continue
        if k.path in (now, s.path) or _same_person(k.who, p.who):
            return True
    return False


def standing(p: Proposal, held: Held | None, kept: Sequence[Kept] = ()) -> Standing:
    """How `p` stands: `held` its record, None where there is none; `kept` the refusals of that record."""
    if held is None or p.gone or not p.sets:
        return Standing(ABSENT)
    slot, there = _slot(p, held)
    if not there:
        return Standing(ABSENT)
    left: list[Set] = []
    refused = other = False
    for s in p.sets:
        path = at_slot(s.path, slot)
        now = _plain(held, path, held.value(path))
        if now == _plain(held, path, s.value):
            continue
        if now != _plain(held, path, s.was):
            other = True
        elif _refused(p, s, path, held, kept):
            refused = True
        else:
            left.append(replace(s, path=path))
    comment = None
    if p.comment is not None:
        path = at_slot(p.comment[0], slot)
        if _plain(held, path, held.value(path)) == _plain(held, path, p.comment[1]):
            comment = (path, p.comment[1])
    state = WAITING if left else KEPT if refused else CHANGED if other else TAKEN
    return Standing(state, tuple(left), slot, comment)


__all__ = ["ABSENT", "CHANGED", "KEPT", "STATES", "TAKEN", "WAITING", "Held", "Standing", "standing"]
