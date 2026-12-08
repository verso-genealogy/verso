"""What making a value a book's default would take off its records: the advice for a book's `RecordDefaults`.

A book whose records write the same status, residence or cause out, record after record, says it more briefly with
that value as its default. `advise_defaults` answers, for each field of a record set's `RecordDefaults`, which values
its records write where the default would stand, and for the most written of them what making it the default «as is»
does — every record saying what it says now:

* **pinned** — the persons (a death's cause: the records) that stand on the default today, with no value of their own:
  the change would write the value they have onto them, so that nothing they say moves;
* **stripped** — the values written out that the new default makes redundant and that come off;
* **newly set** — those standing on the default that have no value today (a default never set): «as is» cannot hold
  them, so the change would give them one; **followers** — a newborn whose status follows a parent and would move.

A candidate's `gain` is `stripped - pinned`, and none where anything a record says would move or where a value the
change makes redundant cannot come off (the change is then refused whole).

Every answer is the library's own rules, never a copy of them:

* who stands on a default is what `RecordDefaults.apply_to_*` does, read off the records replayed (`replay_record`) with
  the field set to a value no record writes: the persons who take it stand on that field;
* what the change makes redundant is the redundancy rules' word (`lint_records`: VSR001, SLC005, CSR001 of a status,
  SLC004, BRD001, DRA002 of a residence, SLC003 of a cause) — the findings the book with the change has and the book
  as it stands has not;
* what comes off is a value one of those findings names whose removal changes nothing the record says (the record
  replayed with and without it), and that was not redundant already (the book's own), as rounds: a value taken off
  may make another redundant.

This is what a change «как есть» of the book's defaults does on records JSON (the App's book edit, its dry run): the
advice is that dry run, made fast. Its cost is a few replays of the book, whatever the number of values tried — the
field set to a value no record writes stands for every value at once —, and the replays of the records that write a
tried value out. `Memo` keeps the records replayed: a caller that keeps one (for as long as the workspace's tables
stay as they are: a name's sex comes from the names table) asks a book again for the price of a lookup.
"""
from __future__ import annotations

import copy
import json
from collections import Counter, OrderedDict
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from verso.core.records import FormatError
from verso.core.records.encode import encode_value
from verso.core.records.fields import PERSON, role_of, vocabulary
from verso.core.records.replay import Position, replay_record
from verso.core.records.ui import load_ui
from verso.core.written import WRAPPER_ATTR, WRITTEN_ATTR
from verso.ru.domain import causes_of_death, statuses
from verso.ru.dsl.describe import catalogs, status_catalog
from verso.ru.linters.on_json import Finding, Unsupported, lint_records

__all__ = ["CODES", "Candidate", "FieldAdvice", "Memo", "advise_defaults", "fields_of"]

#: What each field of `RecordDefaults` gives: a person's status or residence, a death's cause.
_STATUS, _RESIDENCE, _CAUSE = "status", "residence", "cause_of_death"
_KIND_OF = {"residence": _RESIDENCE, "cause_of_death": _CAUSE}
#: The redundancy rules that find a written value equal to what a book gives it, by what the value is: the codes a
#: change of the book's defaults strips by (BRD002 is BRD001 written positionally: the export cannot tell them apart).
CODES: Mapping[str, tuple[str, ...]] = {_STATUS: ("CSR001", "SLC005", "VSR001"),
                                        _RESIDENCE: ("BRD001", "DRA002", "SLC004"),
                                        _CAUSE: ("SLC003",)}
#: The slots whose status follows a parent's (`_derive_child_status`), by record kind; a newborn's is never written
#: onto it «as is» (its status is its parent's to give).
_FOLLOWERS = {"birth": "child", "christening": "child", "death": "deceased"}
_NEVER_PINNED = {"birth": "child", "christening": "child"}
#: At most this many rounds of taking values off: a value taken off may make the next one redundant.
_ROUNDS = 4
#: A value no record writes: the field set to it shows whom the field reaches.
_MARK = "verso-advice:"
#: A cause the record does not state, as a death that stands on no default is pinned: the cause catalog's empty text.
_NO_CAUSE = {"text": "", "type": "cause"}

type Node = Mapping[str, Any]
#: A value a default reaches: (the record's place in the set, the person's role, its slot — an item's place in its
#: list —, the field); a record's own cause has the role "".
type Spot = tuple[int, str, int | None, str]


def fields_of(kind: str) -> tuple[str, ...]:
    """The fields of `RecordDefaults` a record set of `kind` reads (`ui-v1.json`'s `fills`)."""
    return tuple(f["field"] for f in load_ui()["books"].get(kind, {}).get("fills", ()))


def _kind_of(name: str) -> str:
    return _KIND_OF.get(name, _STATUS)


def _text(value: object) -> str | None:
    """The words a value says, as a book compares them: a constant's and a literal's alike."""
    if isinstance(value, Mapping):
        value = value.get("text")
    return str(value) if value else None


def _key(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


# --- the records replayed ------------------------------------------------------------------------------

class Memo:
    """The records a book's advice replayed, by what they were replayed from (the record's node, its set's header, its
    leaf and place). Valid while the workspace's tables stay as they are; at most `size` records are kept."""

    def __init__(self, size: int = 20_000) -> None:
        self.size = size
        self._kept: OrderedDict[tuple[str, str, str | None, int], object] = OrderedDict()
        self._said: dict[tuple[str, str, str | None, int], object] = {}

    def get(self, key: tuple[str, str, str | None, int]) -> object | None:
        found = self._kept.get(key)
        if found is not None:
            self._kept.move_to_end(key)
        return found

    def put(self, key: tuple[str, str, str | None, int], record: object) -> None:
        self._kept[key] = record
        self._kept.move_to_end(key)
        while len(self._kept) > self.size:
            gone, _ = self._kept.popitem(last=False)
            self._said.pop(gone, None)

    def said(self, key: tuple[str, str, str | None, int], record: object) -> object:
        """What the record kept under `key` says (`_says`), worked out once."""
        if key not in self._said:
            self._said[key] = _says(record)
        return self._said[key]


class _Unreadable(Exception):
    """A record of the book does not replay: the book gets no advice."""


@dataclass
class _Book:
    data: Node
    index: int
    memo: Memo

    def __post_init__(self) -> None:
        self.doc: Node = self.data["documents"][self.index]
        self.header: dict[str, Any] = {k: v for k, v in self.doc.items() if k != "pages"}
        self.rows: list[tuple[str | None, Node]] = [(run.get("page"), node) for run in self.doc.get("pages", ())
                                                    for node in run.get("records", ())]
        self.keys = [_key(node) for _, node in self.rows]
        self.defaults: dict[str, Any] = dict(self.header.get("written", {}).get("defaults") or {})
        self._constants: dict[str, set[str]] | None = None

    @property
    def constants(self) -> dict[str, set[str]]:
        """The catalogs' constants by code, read once for the book's advice (`_constants`)."""
        if self._constants is None:
            self._constants = _constants()
        return self._constants

    def with_defaults(self, defaults: Mapping[str, Any]) -> dict[str, Any]:
        written = dict(self.header.get("written", {}))
        written["defaults"] = dict(defaults)
        return {**self.header, "written": written}

    def built(self, i: int, node: Node, header: Mapping[str, Any], header_key: str, node_key: str | None = None) -> Any:
        """The record `node` stands for at place `i`, replayed alone under `header` (kept in the memo)."""
        key = (header_key, node_key if node_key is not None else _key(node), self.rows[i][0], i)
        found = self.memo.get(key)
        if found is None:
            try:
                found = replay_record(node, header=header, page=self.rows[i][0], position=Position(ordinal=i))
            except (FormatError, KeyError, TypeError, ValueError, AttributeError) as exc:
                raise _Unreadable(str(exc)) from exc
            self.memo.put(key, found)
        return found

    def says(self, i: int, node: Node, header: Mapping[str, Any], header_key: str, node_key: str | None = None) -> object:
        """What the record `built` replays says, as two are compared (`_says`), kept with it."""
        node_key = node_key if node_key is not None else _key(node)
        record = self.built(i, node, header, header_key, node_key)
        return self.memo.said((header_key, node_key, self.rows[i][0], i), record)

    def all_built(self, header: Mapping[str, Any]) -> list[Any]:
        header_key = _key(header)
        return [self.built(i, node, header, header_key, self.keys[i]) for i, (_, node) in enumerate(self.rows)]


def _people(record: Any) -> Iterator[tuple[str, int | None, Any]]:
    """(role, slot, person) of every person of a replayed record — a person of a list by its place in it."""
    voc = vocabulary()
    for f in voc.specs[type(record)].fields:
        value = getattr(record, f.name, None)
        if value is None:
            continue
        if f.type == PERSON:
            role, slot = role_of(f.name)
            yield role, slot, value
        elif f.name in voc.item_roles:
            for k, item in enumerate(value):
                if getattr(item, "person", None) is not None:
                    yield voc.item_roles[f.name], k, item.person


def _values(i: int, record: Any) -> dict[Spot, Any]:
    """Every value a book's defaults may give in a replayed record: each person's status and residence, a death's cause
    — as the record holds them (None: none)."""
    out: dict[Spot, Any] = {}
    for role, slot, person in _people(record):
        for name in (_STATUS, _RESIDENCE):
            out[(i, role, slot, name)] = getattr(person, name, None) or None
    if hasattr(record, _CAUSE):
        out[(i, "", None, _CAUSE)] = getattr(record, _CAUSE, None) or None
    return out


def _persona(node: Node, role: str, slot: int | None, *, listed: bool) -> dict[str, Any] | None:
    """The persona of `node` a spot names: a person of a list by its place among its role's personas."""
    if listed:
        mine = [p for p in node.get("persons", ()) if p.get("role") == role]
        return mine[slot] if slot is not None and slot < len(mine) else None
    return next((p for p in node.get("persons", ()) if p.get("role") == role and p.get("slot") == slot), None)


def _listed(role: str) -> bool:
    return role in set(vocabulary().item_roles.values())


def _written_at(node: Node, spot: Spot, cause_key: str) -> tuple[bool, Any]:
    """(whether the record writes the spot's value, the value written)."""
    _, role, slot, name = spot
    if role == "":
        written = node.get("written", {})
        return cause_key in written, written.get(cause_key)
    persona = _persona(node, role, slot, listed=_listed(role))
    written = persona.get("written", {}) if persona is not None else {}
    return name in written, written.get(name)


def _says(obj: object, seen: set[int] | None = None) -> object:
    """What a replayed record says, as two of them are compared: every value of it and of its persons, but what the
    call wrote (`_written`, `_wrapper`) and the marks that a value came from the book (`status_defaulted`)."""
    seen = set() if seen is None else seen
    if isinstance(obj, Enum):
        return f"{type(obj).__name__}.{obj.name}"
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    if isinstance(obj, str):
        return [type(obj).__name__, str(obj), sorted((k, str(v)) for k, v in vars(obj).items())
                if hasattr(obj, "__dict__") else None]
    if isinstance(obj, Mapping):
        return {str(k): _says(v, seen) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_says(v, seen) for v in obj]
    if not hasattr(obj, "__dict__"):
        return repr(obj)
    if id(obj) in seen:
        return "<seen>"
    seen.add(id(obj))
    return [type(obj).__name__, {k: _says(v, seen) for k, v in vars(obj).items()
                                 if k not in (WRITTEN_ATTR, WRAPPER_ATTR) and not k.endswith("_defaulted")}]


# --- the answer ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Candidate:
    """A value of a field, as the records JSON writes it, and what making it the book's default «as is» does.

    `written` is how many persons (records, for a cause) write it out where the default would stand — what the
    candidates are ranked by. `tried` says whether the change was counted; the counts below are of a tried one:
    `stripped` values taken off, `pinned` values written onto those standing on the default, `newly_set` and
    `followers` the values that would move (`records`: the ids of their records), `refused` — a value the change makes
    redundant that cannot come off."""
    value: Any
    written: int
    tried: bool = False
    stripped: int = 0
    pinned: int = 0
    newly_set: int = 0
    followers: int = 0
    records: tuple[str, ...] = ()
    refused: bool = False

    @property
    def gain(self) -> int | None:
        """How many fewer values the records write out with this value as the default, every record saying what it
        says now; None where that cannot be (not tried, refused, or a value moves)."""
        if not self.tried or self.refused or self.newly_set or self.followers:
            return None
        return self.stripped - self.pinned


@dataclass(frozen=True)
class FieldAdvice:
    """One field of a book's `RecordDefaults`: its value now (None: not set), how many persons (records) stand on it
    with no value of their own (`standing`), and the values its records write out where it would stand, the most
    written first."""
    field: str
    value: Any
    standing: int
    candidates: tuple[Candidate, ...] = ()

    def best(self, least: int) -> Candidate | None:
        """The tried candidate with the greatest gain, when that gain is at least `least` and no other ties it."""
        tried = [c for c in self.candidates if c.gain is not None]
        if not tried:
            return None
        top = max(c.gain or 0 for c in tried)
        winners = [c for c in tried if c.gain == top]
        return winners[0] if top >= least and len(winners) == 1 else None


# --- who stands on a default -------------------------------------------------------------------------------

def _follower(book: _Book, spot: Spot, table: Mapping[str, str]) -> bool:
    """Whether a spot is a status `table` names for its record's kind (a newborn's, a deceased's)."""
    return spot[3] == _STATUS and table.get(str(book.rows[spot[0]][1].get("kind"))) == spot[1]


def _standing(book: _Book, name: str) -> list[Spot]:
    """The spots field `name` gives a value: the field set to a value no record writes, the records replayed, every
    spot that took it — but a newborn's (a deceased's) status, which follows a parent's: what it does is asked once
    the others are pinned (`_again`)."""
    mark = _MARK + name
    marked = book.with_defaults({**book.defaults, name: mark})
    return [spot for i, record in enumerate(book.all_built(marked)) for spot, value in _values(i, record).items()
            if value is not None and str(value) == mark and not _follower(book, spot, _FOLLOWERS)]


def _copied(node: Node) -> dict[str, Any]:
    """A record to write into: itself, its `written` and each persona with its `written` copied — what a pin, a value
    taken off, writes to; the values themselves are shared, and nothing writes into them."""
    out = dict(node)
    if "written" in out:
        out["written"] = dict(out["written"])
    if "persons" in out:
        out["persons"] = [{**p, "written": dict(p.get("written", {}))} if "written" in p else dict(p)
                          for p in out["persons"]]
    return out


def _pinned_node(node: Node, pins: Sequence[Spot], was: Sequence[dict[Spot, Any]]) -> dict[str, Any]:
    """A record with each of `pins` given the value it has now, written: a death with no cause «not in the document»."""
    out = _copied(node)
    for s in pins:
        old = was[s[0]][s]
        _write(out, s, _encoded(old, s[3]) if old is not None else copy.deepcopy(_NO_CAUSE), _CAUSE)
    return out


def _again(book: _Book, name: str, pins: Sequence[Spot], was: Sequence[dict[Spot, Any]]) -> dict[Spot, str]:
    """What else moves once `pins` are written and field `name` changed (set to a value no record writes): a value a
    record derives from a pinned one (a newborn's residence, its father's now written, no longer its mother's), a
    newborn's or a deceased's status, which follows a parent's or takes the default. {spot: the value it takes}."""
    mark = _MARK + name
    marked = book.with_defaults({**book.defaults, name: mark})
    header_key = _key(marked)
    pinned = set(pins)
    out: dict[Spot, str] = {}
    by_record: dict[int, list[Spot]] = {}
    for s in pins:
        by_record.setdefault(s[0], []).append(s)
    for i, (_, node) in enumerate(book.rows):
        mine = by_record.get(i, [])
        record = book.built(i, _pinned_node(node, mine, was) if mine else node, marked, header_key,
                            None if mine else book.keys[i])
        for spot, value in _values(i, record).items():
            if spot in pinned:
                continue
            old = was[i].get(spot)
            now = None if value is None else str(value)
            if now != (None if old is None else str(old)) and (mine or now == mark):
                out[spot] = now or ""
    return out


# --- the change «as is», counted -------------------------------------------------------------------------

def _constants() -> dict[str, set[str]]:
    """Each constant's code with its words, of the statuses' catalog and the other catalogs."""
    out: dict[str, set[str]] = {}
    for code, text, _ in status_catalog():
        out.setdefault(code, set()).add(text)
    for constants in catalogs().values():
        for c in constants:
            out.setdefault(c.code, set()).add(c.text)
    return out


def _flagged(found: Finding, constants: Mapping[str, set[str]]) -> set[str] | None:
    """The words of the value a finding names (its `value` or `status` param): a constant's code is read as the
    constant's words. None: it names none."""
    code = found.params.get("value", found.params.get("status"))
    if not isinstance(code, str):
        return None
    return {code, *constants.get(code, ())}


def _identity(found: Finding) -> tuple[str, str, str, str, str | None]:
    return found.record, found.code, found.variant, json.dumps(found.params, sort_keys=True, default=str), found.token


def _lint(data: Node, doc: Node, codes: Collection[str]) -> list[Finding]:
    one = {**data, "documents": [doc]}
    try:
        return lint_records(one, codes=codes)
    except Unsupported as refusal:
        return list(refusal.findings)


def _new(had: Sequence[Finding], now: Sequence[Finding]) -> list[Finding]:
    known = Counter(_identity(f) for f in had)
    out: list[Finding] = []
    for f in now:
        if known[_identity(f)] > 0:
            known[_identity(f)] -= 1
        else:
            out.append(f)
    return out


@dataclass
class _Change:
    """A book with one default changed «as is», as records JSON: the working document, rebuilt record by record."""
    book: _Book
    name: str
    value: Any
    doc: dict[str, Any] = field(init=False)
    header: dict[str, Any] = field(init=False)
    header_key: str = field(init=False)

    def __post_init__(self) -> None:
        self.doc = copy.deepcopy(dict(self.book.doc))
        self.header = self.book.with_defaults({**self.book.defaults, self.name: self.value})
        self.doc["written"] = self.header["written"]
        self.header_key = _key(self.header)

    def nodes(self) -> list[dict[str, Any]]:
        return [node for run in self.doc.get("pages", ()) for node in run.get("records", ())]

    def built(self, i: int, node: Node) -> Any:
        return self.book.built(i, node, self.header, self.header_key)

    def says(self, i: int, node: Node) -> object:
        return self.book.says(i, node, self.header, self.header_key)


def _write(node: dict[str, Any], spot: Spot, value: Any, cause_key: str) -> None:
    _, role, slot, name = spot
    if role == "":
        node.setdefault("written", {})[cause_key] = value
        return
    persona = _persona(node, role, slot, listed=_listed(role))
    if persona is not None:
        persona.setdefault("written", {})[name] = value


def _drop(node: Node, spot: Spot, cause_key: str) -> dict[str, Any]:
    out = _copied(node)
    _, role, slot, name = spot
    if role == "":
        out.get("written", {}).pop(cause_key, None)
    else:
        persona = _persona(out, role, slot, listed=_listed(role))
        if persona is not None:
            persona.get("written", {}).pop(name, None)
    return out


def _encoded(value: object, name: str) -> Any:
    """A value a replayed record holds, as its records JSON writes it."""
    voc = vocabulary()
    if name == _CAUSE:
        from verso.ru.dsl.records.deaths import Death
        return encode_value(value, voc.specs[Death].field(_CAUSE).type)
    from verso.ru.domain.person import Person
    return encode_value(value, voc.specs[Person].field(name).type)


def _try(data: Node, book: _Book, name: str, value: Any, count: int, standing: Sequence[Spot],
         was: Sequence[dict[Spot, Any]], had: Sequence[Finding]) -> Candidate:
    """`value` made the default of field `name` «as is», counted: the persons standing on it pinned to what they have
    (none where they have nothing), then whatever moved for that pinned too (`_again`), then the values the change
    made redundant taken off (`lint_records`, `_neutral`). A record that no longer builds once pinned (a woman who
    stood on the men's default, given its constant) refuses the change, as the book edit refuses it."""
    try:
        return _counted(data, book, name, value, count, standing, was, had)
    except _Unreadable:
        return Candidate(value, count, tried=True, refused=True)


def _counted(data: Node, book: _Book, name: str, value: Any, count: int, standing: Sequence[Spot],
             was: Sequence[dict[Spot, Any]], had: Sequence[Finding]) -> Candidate:
    words = _text(value)
    kind = _kind_of(name)
    mark = _MARK + name

    def shown(s: Spot) -> str | None:
        old = was[s[0]][s]
        return None if old is None else str(old)
    pins = [s for s in standing if shown(s) != words and (shown(s) is not None or s[3] == _CAUSE)]
    newly = [s for s in standing if shown(s) != words and shown(s) is None and s[3] != _CAUSE]
    follow: list[Spot] = []
    for s, now in _again(book, name, pins, was).items():
        if s in newly or (now == mark and shown(s) == words):
            continue
        if _follower(book, s, _NEVER_PINNED):
            follow.append(s)
        elif shown(s) is None and s[3] != _CAUSE:
            (follow if _follower(book, s, _FOLLOWERS) else newly).append(s)
        else:
            pins.append(s)
    if newly:
        # A newborn's (a deceased's) status follows the value a parent is newly given, which the sentinel of `_again`
        # has no child form of: the records where one is newly given and nothing is pinned are replayed with the value.
        header = book.with_defaults({**book.defaults, name: value})
        header_key = _key(header)
        pinned_in = {s[0] for s in pins}
        for i in sorted({s[0] for s in newly} - pinned_in):
            record = book.built(i, book.rows[i][1], header, header_key, book.keys[i])
            for s, now in _values(i, record).items():
                old = was[i].get(s)
                if (s not in follow and _follower(book, s, _FOLLOWERS)
                        and (None if now is None else str(now)) != (None if old is None else str(old))):
                    follow.append(s)
    rows = book.rows
    moved = sorted({str(rows[s[0]][1].get("id")) for s in newly + follow})
    if newly or follow:
        return Candidate(value, count, tried=True, pinned=len(pins), newly_set=len(newly), followers=len(follow),
                         records=tuple(moved))
    change = _Change(book, name, value)
    nodes = change.nodes()
    for i in {s[0] for s in pins}:
        pinned = _pinned_node(nodes[i], [s for s in pins if s[0] == i], was)
        nodes[i].clear()
        nodes[i].update(pinned)
    codes = CODES[kind]
    taken: list[Spot] = []
    ids = {str(node.get("id")): i for i, node in enumerate(nodes)}
    for rounds in range(_ROUNDS + 1):
        found = _new(had, _lint(data, change.doc, codes))
        if not found:
            break
        removing: dict[int, list[Spot]] = {}
        left = False
        for rid in dict.fromkeys(f.record for f in found):
            i = ids.get(rid)
            if i is None:
                left = True
                break
            node = nodes[i]
            need: Counter[str | None] = Counter()
            for code in {f.code for f in found if f.record == rid}:
                counts: Counter[str | None] = Counter()
                for f in found:
                    if f.record == rid and f.code == code:
                        flagged = _flagged(f, book.constants)
                        counts[None if flagged is None else "\0".join(sorted(flagged))] += 1
                for k, n in counts.items():
                    need[k] = max(need[k], n)
            here: list[tuple[Spot, str | None, bool]] = []
            now = change.built(i, node)
            for spot in _values(i, now):
                if spot[3] != kind:
                    continue
                wrote, written = _written_at(node, spot, _CAUSE)
                if not wrote or written is None:
                    continue
                text = _text(written)
                if not any(w is None or text in w.split("\0") for w in need):
                    continue
                if _already(book, i, spot, written):
                    continue
                without = _drop(node, spot, _CAUSE)
                neutral = _neutral(change, i, node, without)
                here.append((spot, text, neutral))
            for w, wanted in need.items():
                mine = [h for h in here if w is None or h[1] in w.split("\0")]
                if w is not None and sum(1 for h in mine if h[2]) < wanted:
                    left = True
            removing[i] = [h[0] for h in here if h[2]]
            if left:
                break
        if left or rounds == _ROUNDS or not any(removing.values()):
            return Candidate(value, count, tried=True, pinned=len(pins), records=tuple(moved), refused=True)
        for i, spots in removing.items():
            if not spots:
                continue
            before = change.says(i, nodes[i])
            after = nodes[i]
            for spot in spots:
                after = _drop(after, spot, _CAUSE)
            if change.says(i, after) != before:
                return Candidate(value, count, tried=True, pinned=len(pins), records=tuple(moved), refused=True)
            nodes[i].clear()
            nodes[i].update(after)
            taken += spots
    gone = set(taken)
    return Candidate(value, count, tried=True, stripped=len(taken), pinned=len([s for s in pins if s not in gone]),
                     records=tuple(moved))


def _neutral(change: _Change, i: int, node: Node, without: Node) -> bool:
    """Whether the record says the same without the value (a record that does not replay without it does not)."""
    try:
        return change.says(i, node) == change.says(i, without)
    except _Unreadable:
        return False


def _already(book: _Book, i: int, spot: Spot, written: Any) -> bool:
    """Whether the value stood in the book as it is, the same, and was redundant there already: the book's, not the
    change's."""
    node = book.rows[i][1]
    wrote, was = _written_at(node, spot, _CAUSE)
    if not wrote or _key(was) != _key(written):
        return False
    header_key = _key(book.header)
    try:
        return (book.says(i, node, book.header, header_key, book.keys[i])
                == book.says(i, _drop(node, spot, _CAUSE), book.header, header_key))
    except _Unreadable:
        return False


# --- the candidates --------------------------------------------------------------------------------------

def _written_reach(book: _Book, names: Sequence[str]) -> dict[str, dict[str, Counter[str]]]:
    """For each field, the values written out on the spots it would give a value to were they not written — the
    records replayed with every value of those fields taken off and each field set to a value no record writes —
    {field: {words: {the value as written: how many}}}: a constant and a literal of the same words are one value, as
    the book compares them. A ranking: the tried values are counted exactly."""
    kinds = {_kind_of(n) for n in names}
    stripped: list[dict[str, Any]] = []
    any_written = False
    for _, node in book.rows:
        bare = _copied(node)
        for persona in bare.get("persons", ()):
            written = persona.get("written", {})
            for k in kinds & {_STATUS, _RESIDENCE}:
                any_written |= written.pop(k, None) is not None
        if _CAUSE in kinds and bare.get("written", {}).pop(_CAUSE, None) is not None:
            any_written = True
        stripped.append(bare)
    out: dict[str, dict[str, Counter[str]]] = {n: {} for n in names}
    if not any_written:
        return out
    marked = book.with_defaults({**book.defaults, **{n: _MARK + n for n in names}})
    header_key = _key(marked)
    for i, (_, node) in enumerate(book.rows):
        record = book.built(i, stripped[i], marked, header_key)
        for spot, value in _values(i, record).items():
            if value is None or not str(value).startswith(_MARK):
                continue
            name = str(value)[len(_MARK):]
            wrote, written = _written_at(node, spot, _CAUSE)
            words = _text(written) if wrote else None
            if words and name in out:
                out[name].setdefault(words, Counter())[_key(written)] += 1
    return out


_CATALOG = {_STATUS: "status", _CAUSE: "cause"}


def _form(name: str, words: str, forms: Counter[str]) -> Any:
    """The value a candidate is tried as. Words a catalog names are its constant — the first of the catalog's order
    with those words — as a book's dialog writes typed words, whatever form its records write them in (a status
    written as plain words too); other words are the form most of its records write, a mapping before a literal where
    they tie."""
    catalog = _CATALOG.get(_kind_of(name))
    if catalog is not None:
        for constant in catalogs()[catalog]:
            if constant.text == words:
                found = (statuses.catalog().get(constant.code) if catalog == "status"
                         else getattr(causes_of_death, constant.code, None))
                if found is not None:
                    return _encoded(found, _kind_of(name))
    return json.loads(min(forms, key=lambda k: (-forms[k], not k.startswith("{"), k)))


def advise_defaults(data: Node, *, document: int, fields: Collection[str] | None = None, tries: int = 2,
                    least: int = 3, memo: Memo | None = None) -> dict[str, FieldAdvice]:
    """The advice for the defaults of record set `document` of a records-v1 file `data` (its `written.defaults`): for
    each field of `fields` (by default every field its kind reads, `fields_of`), the values written out where it would
    stand, the most written first, the first `tries` of those written at least `least` times tried.

    A value of the field's own words is no candidate; a constant and a literal of the same words are one. A book a record of which does not replay, or that the rules
    cannot read, gets no candidates. Not thread-safe, as `lint_records` is not: run it in the workspace whose tables the
    records read."""
    memo = memo if memo is not None else Memo()
    book = _Book(data, document, memo)
    kind = str(book.doc.get("kind"))
    names = [n for n in fields_of(kind) if fields is None or n in fields]
    try:
        was = [_values(i, record) for i, record in enumerate(book.all_built(book.header))]
        written = _written_reach(book, names)
        had: dict[str, list[Finding]] = {}
        out: dict[str, FieldAdvice] = {}
        for name in names:
            current = book.defaults.get(name)
            standing = _standing(book, name)
            ranked = [(_form(name, words, forms), sum(forms.values()), words) for words, forms in written[name].items()
                      if words != _text(current)]
            candidates: list[Candidate] = []
            for place, (value, n, _) in enumerate(sorted(ranked, key=lambda r: (-r[1], r[2]))):
                if place < tries and n >= least:
                    code_kind = _kind_of(name)
                    if code_kind not in had:
                        had[code_kind] = _lint(data, book.doc, CODES[code_kind])
                    candidates.append(_try(data, book, name, value, n, standing, was, had[code_kind]))
                else:
                    candidates.append(Candidate(value, n))
            out[name] = FieldAdvice(name, current, len(standing), tuple(candidates))
        return out
    except _Unreadable:
        return {name: FieldAdvice(name, book.defaults.get(name), 0) for name in names}
