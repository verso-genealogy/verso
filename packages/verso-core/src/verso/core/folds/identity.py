"""Who a persona is: the answer every reader of a village asks of its folds.

`Identity.of(persona)` is the person a persona of the records belongs to:
- the person's id, when a fold names the persona, its record is admitted, and its slot is a person;
- the persona's own id, when it is admitted and a person and no fold names it;
- None otherwise — a record held back from review, a slot that is no person (an officiant).

A fold's mention of a record not yet admitted is dormant: the fold loads, that persona answers None until
the record is admitted, and the person's other mentions answer as ever. `members` lists every mention, the
dormant ones too. A village without `persons/` has the trivial identity: each admitted person is themself.

A derived person (D1 of the plan: a household's head the roll does not record) has no persona, so `of` never
names it; `persons(include_derived=…)` gives it to a target that emits such persons (`emits_derived`, the
village's `[export] derived_persons`).
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from verso.core import corpus_data
from verso.core.folds.index import IdIndex
from verso.core.folds.model import Folds, Implied, Mention, Person

# The targets that emit derived persons when the village's `[export] derived_persons` says nothing: the
# output of today — the Geni translator emits these profiles, and Familio reads its canonicals.
DERIVED_BY_DEFAULT: tuple[str, ...] = ("geni", "familio")


class Identity:
    """A village's folds over its records' index, answered by one lookup a question."""

    def __init__(self, folds: Folds, index: IdIndex) -> None:
        self.folds = folds
        self.index = index
        self._persons: dict[str, Person] = {p.id: p for p in folds.persons}
        self._folded: dict[str, str] = {}
        for p in folds.persons:
            for m in p.mentions:
                if isinstance(m, Mention):
                    self._folded[m.id] = p.id
        self._of: dict[str, str] = {}
        for persona, entry in index.items():
            if entry.admitted and entry.person:
                self._of[persona] = self._folded.get(persona, persona)
        self._apart: set[frozenset[str]] = set()
        for different in folds.different:
            keys = [self._key(item if isinstance(item, str) else item.id) for item in different.items]
            for i, a in enumerate(keys):
                for b in keys[i + 1:]:
                    if a != b:
                        self._apart.add(frozenset((a, b)))

    @classmethod
    def trivial(cls, index: IdIndex, village: str = "") -> Identity:
        """The identity of a village without folds: each admitted person is themself."""
        return cls(Folds(village), index)

    def _key(self, id_: str) -> str:
        return self._folded.get(id_, id_)

    def of(self, persona_id: str) -> str | None:
        """The person a persona belongs to, None for one not admitted or no person."""
        return self._of.get(persona_id)

    def members(self, person_id: str) -> tuple[str, ...]:
        """The personas a person's fold names, dormant ones too; an unfolded persona is its own one member."""
        person = self._persons.get(person_id)
        if person is not None:
            return tuple(m.id for m in person.mentions if isinstance(m, Mention))
        return (person_id,) if person_id in self.index and person_id not in self._folded else ()

    def implied(self, person_id: str) -> tuple[Implied, ...]:
        """A person's implied mentions: the records that imply them without writing them."""
        person = self._persons.get(person_id)
        return tuple(m for m in person.mentions if isinstance(m, Implied)) if person is not None else ()

    def persons(self, *, include_derived: bool = True) -> tuple[Person, ...]:
        """The folds' persons, in the order written; without the derived ones unless asked."""
        return tuple(p for p in self.folds.persons if include_derived or not p.derived)

    def person(self, person_id: str) -> Person | None:
        return self._persons.get(person_id)

    def derived(self, person_id: str) -> bool:
        """Whether a person is derived: every mention implied, no record writes them."""
        person = self._persons.get(person_id)
        return person is not None and person.derived

    def is_folded(self, persona_id: str) -> bool:
        """Whether a fold names the persona."""
        return persona_id in self._folded

    def apart(self, a: str, b: str) -> bool:
        """Whether `different(…)` keeps two personas (or persons) apart; symmetric."""
        ka, kb = self._key(a), self._key(b)
        return ka != kb and frozenset((ka, kb)) in self._apart

    def partition(self) -> Mapping[str, tuple[str, ...]]:
        """Every admitted person's personas, by the person each answers to (`of`), in the index's order."""
        out: dict[str, list[str]] = {}
        for persona, person in self._of.items():
            out.setdefault(person, []).append(persona)
        return {k: tuple(v) for k, v in out.items()}


def emits_derived(village_dir: str | Path, target: str) -> bool:
    """Whether `target` emits the village's derived persons: its `[export] derived_persons`, else the default."""
    chosen = corpus_data.village(village_dir).derived_persons
    return target in (DERIVED_BY_DEFAULT if chosen is None else chosen)
