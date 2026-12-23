"""The tags a village's repeated numbers take, the sex its godparents' ids need, and the ids that move with them
(rule r1, `tag=`; `verso r1-rekey`).

A book that repeats a number cites each repeat by its tag (`verso.core.records.ids`): the first of a group — the
records of one book, one sex, one number, in the export's order — states none and keeps its id, each other its own.
Where every record of a group stands in a month of its own (a book numbered anew each month), a repeat's tag is its
month (`февр`, `март`); otherwise the letters in order (`b`, `c`, … `z`, then `aa`, `ab`, …), passing over a tag the
group holds already.
The records without a number are a group of their own book and sex, tagged alike. A book written in two record sets
names its documents alike: the second set and after state a letter (`tag="b"` on the set), which names the document
and not its records — the records of one book share one numbering whatever set holds them.

Where a village names its godparents by sex (`[records] r1_tags`), a godparent's sex is the one `gender=` states,
else the slot's (`verso.ru.records.cite.godparent_sex`) — never the names' dictionary. A godparent the record holds
as of the other sex than the slot's (its name, its patronymic, its status: `Person.gender`), with no `gender=`, gets
that sex written, so the godmother in a godfather's slot is named `godmother`.

`plan` reads a village and changes nothing on disk; it sets the plan on the objects it loaded to count the new ids.
"""
from __future__ import annotations

import itertools
import string
from collections import defaultdict
from collections.abc import Container, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from verso.core import corpus_data, plugins, ratchet
from verso.core.folds.index import persona_slots
from verso.core.pipeline.load import village_modules
from verso.core.records.ids import Ids, RecordIds, book_key, document_tag, entry_token, walk
from verso.core.written import WRITTEN_ATTR, written_of
from verso.ru.dsl.records.births import Birth
from verso.ru.dsl.records.deaths import Death
from verso.ru.dsl.records.divorces import Divorce
from verso.ru.dsl.records.marriages import Marriage
from verso.ru.gender import Gender
from verso.ru.records.cite import SLOT_SEX, stated_sex

# A month as a tag: its short Russian name, as a book numbered by the month is cited.
MONTH_TAGS = {1: "янв", 2: "февр", 3: "март", 4: "апр", 5: "май", 6: "июнь",  # i18n: content
              7: "июль", 8: "авг", 9: "сент", 10: "окт", 11: "нояб", 12: "дек"}  # i18n: content


def tag_letters(used: Container[str]) -> Iterator[str]:
    """The letters a group's repeats take, in order: `b` … `z`, then `aa`, `ab` … `zz`, `aaa` …, without end,
    passing over a tag the group holds already (`used`, read as each letter is taken)."""
    for size in itertools.count(1):
        for letters in itertools.product(string.ascii_lowercase, repeat=size):
            letter = "".join(letters)
            if letter != "a" and letter not in used:
                yield letter


@dataclass(frozen=True)
class Tag:
    """A repeat to state its tag: the file it is written in, the record, the tag."""
    file: Path
    record: Any
    tag: str


@dataclass(frozen=True)
class Sex:
    """A godparent whose sex is to be written (`gender=`): the file, the record, the slot, the sex (`MALE`)."""
    file: Path
    record: Any
    slot: int
    sex: str


@dataclass(frozen=True)
class SetTag:
    """A record set to state its tag among the sets of its book: the file, the set, the tag."""
    file: Path
    record_set: Any
    tag: str


@dataclass
class Plan:
    """What `verso r1-rekey` writes into a village: its tags, its godparents' sexes, and every record's and
    persona's id that moves (old → new, in the export's order), the documents' ids among them; `walked` is every
    record read, with its file and its set, in that order, `sets` every record set (with its file); `skipped` the
    files that did not load (their records are not read); `held` each file's records in the ratchet's order
    (`ratchet.runtime_records`), True where the record is unreviewed — the ones a line of the list can name."""
    village: Path
    tags: list[Tag] = field(default_factory=list[Tag])
    genders: list[Sex] = field(default_factory=list[Sex])
    renames: dict[str, str] = field(default_factory=dict[str, str])
    walked: list[tuple[Path, Any, Any]] = field(default_factory=list[tuple[Path, Any, Any]])
    skipped: list[tuple[Path, Exception]] = field(default_factory=list[tuple[Path, Exception]])
    set_tags: list[SetTag] = field(default_factory=list[SetTag])
    sets: list[tuple[Path, Any]] = field(default_factory=list[tuple[Path, Any]])
    held: dict[Path, list[bool]] = field(default_factory=dict[Path, list[bool]])
    #: The old ids of `renames` a Geni resource may be keyed by: of a record whose id is not counted. A counted one (a
    #: repeat without its tag) keys nothing (`geni.keys.counted_record`), nor does a set's.
    keyed: list[str] = field(default_factory=list[str])


def month_of(record: Any) -> int | None:
    """The month a record stands in in its book: a birth's (else its christening's), a death's, a wedding's, an
    act of divorce's, a roll's; None where the record states none."""
    if isinstance(record, Birth):
        month = record.b_month or record.k_month
    elif isinstance(record, (Death, Divorce)):
        month = record.d_month
    elif isinstance(record, Marriage):
        month = record.w_month
    else:
        month = getattr(record, "record_month", None)
    return int(month) if month is not None else None


def plan_tags(walked: Iterable[tuple[Path, Any, Any]]) -> list[Tag]:
    """Every repeat but the first of its group that states no tag, with the tag it is to state."""
    groups: dict[tuple[str, str, str], list[tuple[Path, Any]]] = defaultdict(list)
    for file, record_set, record in walked:
        token = entry_token(record)
        groups[(str(book_key(record_set, record)), token.prefix, token.number)].append((file, record))
    out: list[Tag] = []
    for members in groups.values():
        untagged = [(f, r) for f, r in members if getattr(r, "tag", None) is None]
        if len(untagged) < 2:
            continue
        used = {r.tag for _, r in members if getattr(r, "tag", None) is not None}
        months = [month_of(r) for _, r in members]
        monthly = None not in months and len(set(months)) == len(months)
        letters = tag_letters(used)
        for file, record in untagged[1:]:
            month = month_of(record)
            tag = MONTH_TAGS[month] if monthly and month is not None and MONTH_TAGS[month] not in used else None
            tag = tag or next(letters)
            used.add(tag)
            out.append(Tag(file, record, tag))
    return out


def _rel(village: Path, file: Path) -> str:
    return file.relative_to(village).as_posix()


def plan_set_tags(village: Path, sets: Iterable[tuple[Path, Any]]) -> list[SetTag]:
    """Every record set but the first of its book (its document's id, the year of its file's directory for a book
    that states none) that states no tag, with the letter it is to state."""
    groups: dict[str, list[tuple[Path, Any]]] = defaultdict(list)
    for file, record_set in sets:
        groups[Ids().document_id(book_key(record_set), _rel(village, file))].append((file, record_set))
    out: list[SetTag] = []
    for members in groups.values():
        untagged = [(f, s) for f, s in members if document_tag(s) is None]
        if len(untagged) < 2:
            continue
        used = {document_tag(s) for _, s in members} - {None}
        letters = tag_letters(used)
        out.extend(SetTag(file, record_set, next(letters)) for file, record_set in untagged[1:])
    return out


def _documents(village: Path, sets: Iterable[tuple[Path, Any]]) -> dict[int, str]:
    ids = Ids()
    return {id(s): ids.document_id(book_key(s), _rel(village, f), document_tag(s)) for f, s in sets}


def plan_sexes(walked: Iterable[tuple[Path, Any, Any]]) -> list[Sex]:
    """Every godparent of a birth with no `gender=` whom the record holds as of the other sex than the slot's."""
    out: list[Sex] = []
    for file, _, record in walked:
        if not isinstance(record, Birth):
            continue
        for slot, default in SLOT_SEX.items():
            person = getattr(record, f"god_parent{slot}", None)
            if person is None or stated_sex(person) is not None:
                continue
            sex = getattr(getattr(person, "gender", None), "name", None)
            if sex is not None and sex != default:
                out.append(Sex(file, record, slot, sex))
    return out


def _ids(walked: list[tuple[Path, Any, Any]], namespaces: list[dict[str, object]], *, roles_by_sex: bool
         ) -> dict[int, tuple[str, dict[tuple[str, int | None], str]]]:
    ids = RecordIds(roles_by_sex=roles_by_sex)
    for namespace in namespaces:
        ids.walk(namespace)
    return {id(record): (ids(record), {(role, slot): ids.persona(record, role, slot)
                                       for role, slot, _ in persona_slots(record)})
            for _, _, record in walked}


def plan(village_dir: str | Path) -> Plan:
    """The plan of a village: read, counted before and after, nothing written."""
    village = Path(village_dir)
    namespaces: list[dict[str, object]] = []
    walked: list[tuple[Path, Any, Any]] = []
    seen: set[int] = set()
    skipped: list[tuple[Path, Exception]] = []
    sets: list[tuple[Path, Any]] = []
    held: dict[Path, list[bool]] = {}
    for path, module in village_modules(village, skipped=skipped):
        namespace = dict(vars(module))
        namespaces.append(namespace)
        held[path] = [ratchet.unreviewed(r) for r in ratchet.runtime_records(namespace)]
        for value in namespace.values():
            if plugins.kind_of(value) is not None and all(value is not s for _, s in sets):
                sets.append((path, value))
        for record_set, record in walk(namespace):
            if id(record) not in seen:
                seen.add(id(record))
                walked.append((path, record_set, record))
    before = _ids(walked, namespaces, roles_by_sex=corpus_data.village(village).r1_tags)
    documents = _documents(village, sets)
    tags, sexes, set_tags = plan_tags(walked), plan_sexes(walked), plan_set_tags(village, sets)
    for set_tag in set_tags:
        set_tag.record_set.tag = set_tag.tag
    for tag in tags:
        tag.record.tag = tag.tag
    for sex in sexes:
        person = getattr(sex.record, f"god_parent{sex.slot}")
        setattr(person, WRITTEN_ATTR, {**(written_of(person) or {}), "gender": Gender[sex.sex]})
    after = _ids(walked, namespaces, roles_by_sex=True)
    renames: dict[str, str] = {}
    for (_, record_set), new in zip(sets, _documents(village, sets).values(), strict=True):
        if documents[id(record_set)] != new:
            renames[documents[id(record_set)]] = new
    counted = {id(tag.record) for tag in tags}
    keyed: list[str] = []
    for _, _, record in walked:
        (old, old_personas), (new, new_personas) = before[id(record)], after[id(record)]
        if old != new:
            renames[old] = new
        for slot, persona in old_personas.items():
            if persona != new_personas[slot]:
                renames[persona] = new_personas[slot]
                if id(record) not in counted:
                    keyed.append(persona)
    return Plan(village, tags, sexes, renames, walked, skipped, set_tags, sets, held, keyed)
