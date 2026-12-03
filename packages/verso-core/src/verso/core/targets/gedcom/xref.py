"""Deterministic pointers and `_UID`s."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from verso.core.targets.gedcom.model import Gedcom

# The namespace of every `_UID` verso writes, derived from verso's GEDCOM address and fixed for good:
# changing it changes every `_UID` of every file ever written.
UID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://verso-genealogy.github.io/gedcom")


def uid_of(value: str) -> str:
    """A stable 32-digit upper-hex id (UUID-5 of the namespace) for a value such as an `r1` id."""
    return uuid.uuid5(UID_NAMESPACE, value).hex.upper()


def _numbered(prefix: str, keys: list[str], what: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for key in keys:
        if key in out:
            raise ValueError(f"duplicate {what} key {key!r}")
        out[key] = f"@{prefix}{len(out) + 1}@"
    return out


@dataclass(frozen=True)
class Pointers:
    _individuals: dict[str, str]
    _families: dict[str, str]
    _sources: dict[str, str]
    _repositories: dict[str, str]
    _notes: dict[str, str]

    @staticmethod
    def of(g: Gedcom) -> Pointers:
        return Pointers(
            _numbered("I", [x.key for x in g.individuals], "individual"),
            _numbered("F", [x.key for x in g.families], "family"),
            _numbered("S", [x.key for x in g.sources], "source"),
            _numbered("R", [x.key for x in g.repositories], "repository"),
            _numbered("N", [x.key for x in g.notes], "note"),
        )

    def individual(self, key: str) -> str:
        return self._individuals[key]

    def family(self, key: str) -> str:
        return self._families[key]

    def source(self, key: str) -> str:
        return self._sources[key]

    def repository(self, key: str) -> str:
        return self._repositories[key]

    def note(self, key: str) -> str:
        return self._notes[key]
