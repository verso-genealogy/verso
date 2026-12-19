"""Every persona of a village's records by its `r1` id: its slug, whether its record is admitted, whether it
is a person — what a fold is checked against (`verso.core.folds.load`) and answered from (`Identity`).

The personas are the records JSON's, named as its encoder names them (`persona_slots`): a person field by its
role and slot (`father`, `godparent2`), an item of a list by its role and place (`relative3`; a roll's member
by its number). The slug and the rest are the plugin's (`plugins.FoldRules`): the slug is read off the DSL
objects, never recomputed from the records JSON's names, which a translator may spell otherwise.
"""
from __future__ import annotations

import difflib
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from verso.core import plugins, ratchet
from verso.core.records.fields import PERSON, ListOf, role_of, vocabulary
from verso.core.records.ids import RecordIds, walk
from verso.core.targets.geni.held import ON_GENI


@dataclass(frozen=True, slots=True)
class Entry:
    """A persona: the slug the plugin reads off it, whether its record is admitted, whether it is a person."""
    slug: str
    admitted: bool
    person: bool


@dataclass(frozen=True, slots=True)
class RecordEntry:
    """A record: whether it is admitted, and the roles it implies without writing them, each with its pin —
    the slug of the record's first written person."""
    admitted: bool
    implies: Mapping[str, str]


def _record_of(persona: str) -> str:
    return persona.rsplit("/", 1)[0]


def _book_of(record: str) -> str:
    return record.rsplit("/", 1)[0]


class IdIndex(Mapping[str, Entry]):
    """The personas of a village by id (a `Mapping`), and its records (`records`)."""

    def __init__(self, personas: Mapping[str, Entry], records: Mapping[str, RecordEntry] | None = None) -> None:
        self._personas = dict(personas)
        if records is None:
            records = {_record_of(p): RecordEntry(admitted=e.admitted, implies={}) for p, e in personas.items()}
        self.records: Mapping[str, RecordEntry] = MappingProxyType(dict(records))
        self._books: dict[str, list[str]] | None = None

    def __getitem__(self, key: str) -> Entry:
        return self._personas[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._personas)

    def __len__(self) -> int:
        return len(self._personas)

    def nearest(self, id_: str, n: int = 3, *, record: bool = False) -> list[str]:
        """At most `n` ids of the same book closest to `id_` — a persona's, or with `record` a record's: what a
        load error suggests, never what it picks."""
        if self._books is None:
            books: dict[str, list[str]] = {}
            for p in self._personas:
                books.setdefault(_book_of(_record_of(p)), []).append(p)
            self._books = books
        book = _book_of(id_) if record else _book_of(_record_of(id_))
        pool = self._books.get(book, [])
        if record:
            pool = list(dict.fromkeys(_record_of(p) for p in pool))
        return difflib.get_close_matches(id_, pool, n=n, cutoff=0)


def persona_slots(record: object) -> Iterator[tuple[str, int | None, Any]]:
    """(role, slot, person) for every persona of a record, in the records JSON's order and naming."""
    voc = vocabulary()
    spec = voc.specs[type(record)]
    attrs: dict[str, Any] = vars(record)
    for f in spec.fields:
        value = attrs.get(f.name)
        if f.type == PERSON and value is not None:
            role, slot = role_of(f.name)
            yield role, slot, value
        elif (isinstance(f.type, ListOf) and isinstance(f.type.item, type) and f.type.item in voc.specs
              and f.type.item not in voc.value_classes):
            role, _ = role_of(f.name, item=True)
            for i, item in enumerate(value or []):
                yield role, (item.number if role == "member" else i + 1), item.person


def admitted_by_default(record: object) -> bool:
    """Reviewed, or listed by the village's review ratchet (marked on Geni): what a translator reads."""
    return not ratchet.unreviewed(record) or bool(getattr(record, ON_GENI, False))


def _always(record: object, role: str, slot: int | None) -> bool:  # noqa: ARG001 — FoldRules.is_person's signature
    return True


def build_index(namespaces: Iterable[Mapping[str, object]] | Mapping[Any, Mapping[str, object]],
                ids: RecordIds | None = None, *,
                slug_of: Callable[[Any, str, int | None, Any], str] | None = None,
                admitted: Callable[[Any], bool] | None = None,
                is_person: Callable[[Any, str, int | None], bool] | None = None,
                implies: Callable[[Any], Mapping[str, str]] | None = None,
                roles_by_sex: bool = False) -> IdIndex:
    """The index of one village's records, given its DSL files' namespaces in the export's order (a mapping
    file → namespace is read by its values). `ids` has counted them already (`discover_records(ids=)`); None
    counts them here, its personas named by sex where `roles_by_sex` (the village's `[records] r1_tags`,
    `RecordIds.for_village`). The rules not given are the plugin's (`plugins.folds()`), then the defaults."""
    rules = plugins.folds()
    slug = slug_of or (rules.slug_of if rules is not None else None)
    if slug is None:
        raise plugins.PluginError(plugins.no_folds_message())
    admit = admitted or (rules.admitted if rules is not None and rules.admitted is not None else admitted_by_default)
    person = is_person or (rules.is_person if rules is not None and rules.is_person is not None else _always)
    imply = implies or (rules.implies if rules is not None else None)
    files = list(namespaces.values()) if isinstance(namespaces, Mapping) else list(namespaces)
    if ids is None:
        ids = RecordIds(roles_by_sex=roles_by_sex)
        for namespace in files:
            ids.walk(namespace)
    personas: dict[str, Entry] = {}
    records: dict[str, RecordEntry] = {}
    seen: set[int] = set()
    for namespace in files:
        for _, record in walk(namespace):
            if id(record) in seen:
                continue
            seen.add(id(record))
            record_id = ids(record)
            ok = bool(admit(record))
            records[record_id] = RecordEntry(admitted=ok, implies=MappingProxyType(dict(imply(record))) if imply
                                             else MappingProxyType({}))
            for role, slot, who in persona_slots(record):
                personas[ids.persona(record, role, slot)] = Entry(
                    slug=slug(record, role, slot, who) or "", admitted=ok, person=bool(person(record, role, slot)))
    return IdIndex(personas, records)
