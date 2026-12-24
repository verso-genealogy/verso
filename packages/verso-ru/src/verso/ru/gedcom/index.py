"""The file nodes of an export, replayed once and joined to the objects the facts layer reads.

The facts layer's `Citation` carries no archive, shelfmark or review flag, and an assertion no pointer to the
DSL object; the projection reads them off the same replayed objects `assertions_of` read (`Index`):

- a record's id is its node's `id` — each file's record nodes (`notes.record_nodes`) zipped with the records the
  replayed namespace walks (`ids.walk`), so a repeated number keeps the `~k` its node carries however few files
  are handed in (a `RecordIds` recount would number it among those files alone);
- a persona is named as its record's node names it (`persona`: the node's person of that role and slot), so a
  village that names its godparents by sex (`[records] r1_tags`) is projected by the ids its files hold; a persona's
  node is found by its id, its `Person` by the `SlotIndex` the extractors fill;
- a record is a draft by `verso.core.ratchet.unreviewed` — a record already on Geni included.

The files are taken in their book order (`verso.core.records.order.book_order`, by the DSL file each node names),
whatever order the caller hands them in; no `index.json` is read. Nothing here imports the DSL's loader
(`verso.core.pipeline.load`): the App's records adapter, which may not, projects through this package.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from verso.core import ratchet
from verso.core.records.order import book_order
from verso.core.records.ids import persona_id, walk
from verso.core.records.notes import AI_NOTE, NOTE, record_nodes
from verso.core.records.replay import replay_file
from verso.ru.facts.extract.common import SlotIndex
from verso.ru.facts.model import Persona
from verso.ru.gedcom import vocabulary

if TYPE_CHECKING:
    from verso.ru.domain import Person


class InputRefused(ValueError):
    """File nodes the projection cannot take: of another village than named, of several, or whose record nodes do
    not match the records they replay. The command says so and exits 2 (a `FormatError` of the codec likewise)."""


def record_id_of(persona_id: str) -> str:
    """The record a persona stands in: its id without the last segment (`…/birth/m1/father` → `…/birth/m1`)."""
    return persona_id.rsplit("/", 1)[0]


@dataclass(frozen=True)
class Placed:
    """One record as the export holds it: its set, the replayed record, the leaf it stands on, its node, and the
    file (relative path, as handed in) it came from."""
    record_set: Any
    record: Any
    page: str | None
    node: Mapping[str, Any]
    file: str


@dataclass
class Index:
    files: tuple[tuple[str, Mapping[str, Any]], ...]
    sources: tuple[tuple[str, Any], ...]  # (file, record set) — each set once, for `assertions_of`
    slots: SlotIndex = field(default_factory=SlotIndex)
    _records: dict[str, Placed] = field(default_factory=dict[str, Placed])
    _ids: dict[int, str] = field(default_factory=dict[int, str])
    _persons: dict[str, Mapping[str, Any]] = field(default_factory=dict[str, Mapping[str, Any]])
    _named: dict[tuple[str, str, int | None], str] = field(default_factory=dict[tuple[str, str, int | None], str])

    @staticmethod
    def of(files: Sequence[tuple[str, Mapping[str, Any]]]) -> Index:
        ordered = tuple(sorted(files, key=lambda f: (book_order(Path(str(f[1].get("file", f[0])))), f[0])))
        sources: list[tuple[str, Any]] = []
        index = Index(ordered, ())
        for rel, doc in ordered:
            namespace = replay_file(doc)
            seen: set[int] = set()
            for value in namespace.values():
                if id(value) not in seen:  # an alias is the set it names: read once
                    seen.add(id(value))
                    sources.append((rel, value))
            nodes = record_nodes(doc)
            walked = list(walk(namespace))
            if len(walked) != len(nodes):
                raise InputRefused(f"{rel}: {len(nodes)} record nodes, {len(walked)} records replayed")
            pages = [run["page"] for document in doc["documents"] if "pages" in document
                     for run in document["pages"] for _ in run["records"]]
            for (record_set, record), node, sheet in zip(walked, nodes, pages, strict=True):
                record_id = str(node["id"])
                index._records[record_id] = Placed(record_set, record, sheet, node, rel)
                index._ids[id(record)] = record_id
                for person in node.get("persons", ()):
                    index._persons[str(person["id"])] = person
                    index._named[(record_id, str(person["role"]), person.get("slot"))] = str(person["id"])
        index.sources = tuple(sources)
        return index

    @property
    def village(self) -> str:
        """The one village every file node names; none or several is `InputRefused`."""
        villages = {str(doc.get("village")) for _, doc in self.files}
        if len(villages) != 1:
            raise InputRefused(f"the files name {len(villages)} villages: {sorted(villages)}")
        return villages.pop()

    def ids(self, record: object) -> str:
        """A replayed record's id, as its node carries it (rule r1): what `assertions_of` names personas by."""
        return self._ids[id(record)]

    def persona(self, record: object, role: str, slot: int | None) -> str:
        """A persona's id as its record's node names it: the node's person of `role` and `slot` (a godparent
        `godfather` where the village names roles by sex), else by its slot (`persona_id`)."""
        record_id = self.ids(record)
        return self._named.get((record_id, role, slot)) or persona_id(record_id, role, slot)

    def records(self) -> Iterator[str]:
        """Every record's id, in the export's order."""
        return iter(self._records)

    def record_of(self, record_id: str) -> tuple[Any, Any, str | None, Mapping[str, Any]]:
        """(record set, record, page, node) of a record id."""
        placed = self._records[record_id]
        return placed.record_set, placed.record, placed.page, placed.node

    def file_of(self, record_id: str) -> str:
        return self._records[record_id].file

    def person_node(self, persona_id: str) -> Mapping[str, Any] | None:
        return self._persons.get(persona_id)

    def person_of(self, persona: Persona) -> Person | None:
        """The `Person` the extractors read `persona` from (filled by `assertions_of`)."""
        return cast("Person | None", self.slots.object_of(persona))

    def notes_of(self, record_id: str, *, ai: bool) -> tuple[str, ...]:
        """The `#` notes on a record's node: the researcher's (`note`), then with `ai` an AI's (`ai_note`) marked
        «ИИ: », each in the file's order."""
        return _texts(self._records[record_id].node, ai=ai)

    def file_notes_of(self, path: str, *, ai: bool) -> tuple[str, ...]:
        """The `#` notes on a file's node (its own and those bound to nothing), as `notes_of` gives a record's."""
        return next((_texts(doc, ai=ai) for rel, doc in self.files if rel == path), ())

    def unreviewed(self, record_id: str) -> bool:
        """A draft: `reviewed=False`, whether or not the record is already on Geni."""
        return ratchet.unreviewed(self._records[record_id].record)


def _texts(node: Mapping[str, Any], *, ai: bool) -> tuple[str, ...]:
    """The researcher's notes as written, then with `ai` an AI's, each once opened by the vocabulary's mark («ИИ: …»); an empty
    AI's note (a bare `# ai:`) is none, as an empty note of the researcher's is dropped where the notes are written."""
    marked = node.get(AI_NOTE, ()) if ai else ()
    return (*(str(n["text"]) for n in node.get(NOTE, ())),
            *(vocabulary.word("ai_note", text=str(n["text"])) for n in marked if str(n["text"]).strip()))


@dataclass(frozen=True, eq=False)  # compared and hashed as itself: `Index` is neither
class NodeIds:
    """What `assertions_of` names records and personas by: the ids the file nodes hold — a record's (`Index.ids`),
    a persona's as its node names it (`Index.persona`)."""
    index: Index

    def __call__(self, record: object) -> str:
        return self.index.ids(record)

    def persona(self, record: object, role: str, slot: int | None) -> str:
        return self.index.persona(record, role, slot)
