"""The families one record states: made of its explicit links only, never of a двор or an inference here.

- A `SpouseOf` pair is the family of that pair; a person in two pairs (a widower named with two wives) is in two.
- A family is keyed by the **exact set of a child's stated parents** (its `ParentOf`s): a child of exactly a pair
  is a child of the pair's family; a child of one stated parent is a child of that parent's one-partner family —
  never of the parent's marriage, which would give the child a mother the record does not name; two children of
  one stated parent share it. A child of more than two (a stated and a reconstructed father) is a child of each
  one's family, so that no two of them are made a couple.
- `FosterParentOf` puts the fostered person in the foster parents' family with the pedigree `FOSTER`.
- `MarriedOn` → `MARR`, `DivorcedOn` → `DIV` on the family of the subject's pair (a one-partner family when the
  record names the other no one).
- A person left out of the file (a cleric) takes no place in a family; the family itself is cited with the
  weakest basis it was made of, so a program shows a derived link as weaker.

Partners are in the record's order; which is `HUSB` and which `WIFE` is the writers' (`Layout.slots`).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from verso.core.targets.gedcom import Child, Citation, Event, Family
from verso.ru.facts.model import (
    Assertion, DivorcedOn, FosterParentOf, MarriedOn, ParentOf, Persona, Relational, SpouseOf,
)
from verso.ru.gedcom.events import fact_date
from verso.ru.gedcom.sources import quality_of

type Cite = Callable[[Assertion], Citation]


@dataclass
class _Family:
    partners: tuple[Persona, ...]
    links: list[Assertion] = field(default_factory=list[Assertion])
    children: dict[Persona, Literal["BIRTH", "FOSTER"]] = field(
        default_factory=dict[Persona, Literal["BIRTH", "FOSTER"]])
    events: list[tuple[MarriedOn | DivorcedOn, str]] = field(default_factory=list[tuple[MarriedOn | DivorcedOn, str]])


def family_key(partners: Sequence[str]) -> str:
    """A family's key: its partners' keys, in order — unique in a file, as a persona's id is."""
    return "F:" + "+".join(partners)


def families_of(assertions: Sequence[Assertion], keys: Mapping[Persona, str], *,
                cite: Cite | None = None) -> tuple[Family, ...]:
    """The families of one record's believed `assertions`, among the personas `keys` exports (persona → its
    individual's key), in the order the record first states each."""
    def kept(a: Relational) -> bool:
        return a.subject in keys and a.other in keys

    parents: dict[Persona, list[Persona]] = {}
    fosters: dict[Persona, list[Persona]] = {}
    for a in assertions:
        if isinstance(a, ParentOf | FosterParentOf) and kept(a):
            of = parents if isinstance(a, ParentOf) else fosters
            if a.subject not in of.setdefault(a.other, []):
                of[a.other].append(a.subject)

    made: dict[frozenset[Persona], _Family] = {}

    def family(partners: Sequence[Persona]) -> _Family:
        return made.setdefault(frozenset(partners), _Family(tuple(partners)))

    for a in assertions:
        if isinstance(a, SpouseOf) and kept(a) and a.subject != a.other:
            family((a.subject, a.other)).links.append(a)
        elif isinstance(a, ParentOf | FosterParentOf) and kept(a):
            pedigree: Literal["BIRTH", "FOSTER"] = "BIRTH" if isinstance(a, ParentOf) else "FOSTER"
            stated = (parents if pedigree == "BIRTH" else fosters)[a.other]
            groups = [stated] if len(stated) <= 2 else [[a.subject]]
            for group in groups:
                f = family(group)
                f.links.append(a)
                f.children.setdefault(a.other, pedigree)
    for a in assertions:
        if isinstance(a, MarriedOn | DivorcedOn) and a.subject in keys:
            pair = next((f for f in made.values() if len(f.partners) == 2 and a.subject in f.partners), None)
            f = pair or family((a.subject,))
            tag = "MARR" if isinstance(a, MarriedOn) else "DIV"
            if not any(t == tag and e.date == a.date for e, t in f.events):
                f.events.append((a, tag))
            if not f.links:
                f.links.append(a)
    return tuple(_family(f, keys, cite) for f in made.values())


def _family(f: _Family, keys: Mapping[Persona, str], cite: Cite | None) -> Family:
    partners = tuple(keys[p] for p in f.partners)
    events = tuple(Event(tag, date=fact_date(a.date), citations=(cite(a),) if cite else ()) for a, tag in f.events)
    weakest = min(f.links, key=lambda a: quality_of(a.basis))
    return Family(key=family_key(partners), partners=partners,
                  children=tuple(Child(keys[c], pedigree) for c, pedigree in f.children.items()),
                  events=events, citations=(cite(weakest),) if cite else ())
