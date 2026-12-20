"""What the translator records beside the HCL it writes, never rendered: what each resource was minted from, and
every declaration in the order it was written — the input of the resources' keys (`keys.GeniKeys`).

- a profile's `minted_for` is the DSL person it was minted for, or `HeadOf(household)` for the head a roll implies;
- a union's `key_sources` are `UnionSource`s: the record it was minted from and the role naming it there, or the
  person of the record it was minted for (a godparent's kin, a bride's prior husband); a union merged from several
  carries them all;
- a document is `DocumentOf` its record, or of its record set (a name list's), and a card's further scans by number.

Each is compared by identity: two equal records are two sources. A copy of a union (the union consolidation's
snapshots) keeps its sources themselves, not copies of the records they name.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, eq=False)
class HeadOf:
    """The head of a household its roll implies and does not write: the profile `stub_minted_for` names."""
    household: object

    def __deepcopy__(self, memo: dict[int, Any]) -> HeadOf:
        return self


@dataclass(frozen=True, eq=False)
class UnionSource:
    """A union's source: its record, and either the word naming the union there (`role`: `parents`, `family-3`) or
    the person of the record it was minted for (`mention`)."""
    record: object
    role: str | None = None
    mention: object | None = None

    def __deepcopy__(self, memo: dict[int, Any]) -> UnionSource:
        return self


@dataclass(frozen=True, eq=False)
class DocumentOf:
    """A document's subject: a record, or a record set (`of_set`: a name list's one document); `scan` numbers a
    card's documents, one a scan."""
    subject: object
    of_set: bool = False
    scan: int = 1


@dataclass(frozen=True, eq=False)
class Declaration:
    """One `resource "<rtype>" "<label>" {` the translator wrote into `file`: its label as written (before the
    module's labels are made unique), and what it declares — the `GeniProfile`, the `GeniUnion` or a `DocumentOf`.
    `canonical` marks a profile of the consolidated shards."""
    file: str
    rtype: str
    label: str
    obj: object
    canonical: bool = False
