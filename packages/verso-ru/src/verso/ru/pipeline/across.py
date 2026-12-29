"""The contradictions between records, asked of the records JSON.

A store holds a village as its records-v1 files or as one record a row, and no DSL. `facts_of_files` reads what a whole
export asserts, once, where it comes in; `facts_on_json` what one record of it does, built alone as
`verso.ru.pipeline.signals` builds one, so that a record just edited is reckoned again with the few it touches
(`verso.ru.facts.across.scope`). Both name every record and mention by the ids the nodes hold, and `contradictions` says
the same of either. `folds_of` reads which mentions are one person off the export's `persons.json`.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from verso.core.records.replay import Position, replay_alone
from verso.ru.domain import statuses
from verso.ru.facts.extract.common import SlotIndex
from verso.ru.facts.model import Assertion
from verso.ru.pipeline.facts import assertions_of
from verso.ru.pipeline.replay import Index, NodeIds

__all__ = ["facts_of_files", "facts_on_json", "folds_of"]


def facts_of_files(files: Sequence[tuple[str, Mapping[str, Any]]]) -> list[Assertion]:
    """What a village's record files (path, file node) assert, the unread records included."""
    index = Index.of(files)
    return assertions_of(index.sources, village=index.village, slots=index.slots, drafts=True, ids=NodeIds(index))


class _Lone:
    """The ids of one record's node, as `NodeIds` gives an export's."""

    def __init__(self, node: Mapping[str, Any]) -> None:
        self.id = str(node["id"])
        self._named = {(str(p["role"]), p.get("slot")): str(p["id"]) for p in node.get("persons", ())}

    def __call__(self, _record: object) -> str:
        return self.id

    def persona(self, _record: object, role: str, slot: int | None) -> str:
        from verso.core.records.ids import persona_id

        return self._named.get((role, slot)) or persona_id(self.id, role, slot)


def facts_on_json(node: Mapping[str, Any], *, header: Mapping[str, Any], page: str | None, position: Position,
                  village: str = "") -> list[Assertion]:
    """What one record of a records-v1 file asserts, of any kind, read or unread: its `node`, its set's `header`, the
    leaf it stands on and its place in the set, as `signals_on_json` takes them. A `FormatError` where it cannot be
    built. Runs in the current workspace."""
    with statuses.held():
        built, _record = replay_alone(node, header=header, page=page, position=position, context=False)
        return assertions_of([("", built)], village=village, slots=SlotIndex(), drafts=True, ids=_Lone(node))


def folds_of(persons: Mapping[str, Any]) -> dict[str, str]:
    """Mention → person, of a persons-v1 file: what `contradictions` takes as its folds."""
    return {str(m["id"]): str(person["id"]) for person in persons["persons"] for m in person.get("mentions", ()) if "id" in m}
