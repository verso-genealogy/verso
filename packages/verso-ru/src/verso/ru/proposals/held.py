"""A record of the records JSON as it stands: what a proposal is held against (`verso.core.proposals.state.Held`).

What stands at a path is what the source writes there; a status and a residence nobody wrote are the ones the export
derived, as the page shows them — a book gives most of its people both. Nothing else derived stands: a patronymic
made of the father's name is a hint.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from verso.core.proposals.spec import Who, place
from verso.core.records.ui import load_ui
from verso.ru.proposals.fields import plain

_BY_DEFAULT = frozenset({"status", "residence"})
_PERSON = "person/"


def _at(node: Mapping[str, Any], side: str, path: str) -> object:
    found: Any = node.get(side) or {}
    for key in path.split("."):
        found = found.get(key) if isinstance(found, Mapping) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    return found  # pyright: ignore[reportUnknownVariableType]


def _text(found: object) -> str | None:
    """A JSON value as text: a catalog's word, a number, a code; None for nothing."""
    if isinstance(found, Mapping):
        found = found.get("text")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    if found is None or found == "" or isinstance(found, (Mapping, list)):
        return None
    if isinstance(found, bool):
        return "true" if found else "false"
    return str(found)  # pyright: ignore[reportUnknownArgumentType]


@dataclass(frozen=True)
class NodeHeld:
    """The record `node` of an export's file: `Held` over it."""
    node: Mapping[str, Any]

    def _group(self, name: str) -> str | None:
        """The role the items of a group stand in, by the schema; None for no group of this kind."""
        kind = load_ui()["kinds"].get(self.node["kind"], {})
        return next((g["item"]["role"] for g in kind.get("groups", ()) if g["name"] == name), None)

    def _people(self, role: str) -> list[tuple[int | None, Mapping[str, Any]]]:
        """The personas of a role with the number a path names each by: a slot's own, an item's place from 1."""
        item = self._group(role)
        found = [p for p in self.node.get("persons", ()) if p["role"] == (item or role)]
        if item is not None:
            return list(enumerate(found, 1))
        return [(p.get("slot"), p) for p in found]

    def value(self, path: str) -> str | None:
        at = place(path)
        if at.role is None:
            return _text(_at(self.node, "written", at.field))
        persona = next((p for n, p in self._people(at.role) if n == at.slot), None)
        if persona is None:
            return None
        field = at.field
        if self._group(at.role) is not None:
            if not field.startswith(_PERSON):
                return _text(_at(persona.get("link") or {}, "written", field))
            field = field.removeprefix(_PERSON)
        written = _text(_at(persona, "written", field))
        if written is None and field in _BY_DEFAULT:
            return _text(_at(persona, "derived", field))
        return written

    def slots(self, role: str) -> Sequence[tuple[int, Who]]:
        return [(n, self._who(role, p)) for n, p in self._people(role) if n is not None]

    def plain(self, path: str, text: str) -> str:
        return plain(path, text)

    def who(self, path: str) -> Who | None:
        """Who stands where `path` points; None for the record's own field, and where nobody does."""
        at = place(path)
        if at.role is None:
            return None
        persona = next((p for n, p in self._people(at.role) if n == at.slot), None)
        return None if persona is None else self._who(at.role, persona)

    def _who(self, role: str, persona: Mapping[str, Any]) -> Who:
        given, patronymic, surname = (_text(_at(persona, "written", f"{part}.original")) or ""
                                      for part in ("given", "patronymic", "surname"))
        number = _at(persona.get("link") or {}, "written", "number") if self._group(role) is not None else None
        return Who(given, patronymic, surname, number if isinstance(number, int) else None)


__all__ = ["NodeHeld"]
