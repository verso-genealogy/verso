"""`proposals.toml` and `kept.toml`: their model, and their reading.

    schema = "proposals-v1"                   schema = "kept-v1"
    id     = "<the directory's name>"
    source = "where the readings come from"   [[kept]]
    closed = "2027-01-10"                     record = "r1:…"
                                              who    = { given = "…", patronymic = "…", surname = "" }
    [[proposal]]                              path   = "father/patronymic.original"
    id     = "m21-father"                     value  = "…"            # or clear = true
    record = "r1:…"                           from   = "<sheet>/<proposal>"
    who    = { given = "…", … }               at     = "2027-01-05"
    why    = "…"
      [[proposal.set]]
      path  = "father/patronymic.original"
      was   = "…"                             # "" where nothing is written
      value = "…"                             # or clear = true
      or    = ["…"]                           # other readings, up to three
      [proposal.comment]
      path = "father/comment"
      was  = "…"

`gone = true` on either row says its record is no more (`write.rename_records`). Every value is text, a number and an
age too. Neither reader raises on a bad file: it returns the findings, beside what could be read.
"""
from __future__ import annotations

import datetime
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.i18n import Message
from verso.core.messages import t

SCHEMA = "proposals-v1"
KEPT_SCHEMA = "kept-v1"
FILE = "proposals.toml"
KEPT_FILE = "kept.toml"
MAX_OTHERS = 3
#: The most characters of a reason and of an offered value; what a proposal quotes (`was`) is as long as the record's.
MAX_WHY = 1000
MAX_VALUE = 2000
MAX_RECORD = 300
MAX_PATH = 100
#: The parts of a name `Who` holds, each the record's field `<part>.original`.
PARTS = ("given", "patronymic", "surname")

_SLOT = re.compile(r"[1-9][0-9]{0,3}")
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_TOP_KEYS = frozenset({"schema", "id", "source", "closed", "proposal"})
_PROPOSAL_KEYS = frozenset({"id", "record", "who", "why", "set", "comment", "gone"})
_SET_KEYS = frozenset({"path", "was", "value", "clear", "or"})
_COMMENT_KEYS = frozenset({"path", "was"})
_WHO_KEYS = frozenset({*PARTS, "number"})
_KEPT_KEYS = frozenset({"record", "who", "path", "value", "clear", "from", "at", "gone"})


@dataclass(frozen=True)
class Who:
    """Who stands in the slot a proposal names, as the record writes them; `number` — the source's own, of a
    household's member."""
    given: str
    patronymic: str
    surname: str
    number: int | None = None


@dataclass(frozen=True)
class Set:
    """One field: what stands there (`was`, "" for nothing) and what is offered (`value`, None — nothing)."""
    path: str
    was: str
    value: str | None
    others: tuple[str, ...] = ()


@dataclass(frozen=True)
class Proposal:
    """One question about one person, or about the record's own fields; every `Set` of it is decided together."""
    sheet: str
    id: str
    record: str
    who: Who | None
    why: str
    sets: tuple[Set, ...]
    comment: tuple[str, str] | None = None      # the path and the text of a comment that may have become needless
    gone: bool = False

    @property
    def name(self) -> str:
        """`<sheet>/<id>`: a name, never an identity — a refusal holds to the record, the field and the value."""
        return f"{self.sheet}/{self.id}"


@dataclass(frozen=True)
class Kept:
    """A refusal: of this record, this field, this value (None — of emptying it). `source` is who asked, a word to a
    reader and never read for more: not every proposal is a folder's."""
    record: str
    who: Who | None
    path: str
    value: str | None
    source: str
    at: str
    gone: bool = False


@dataclass(frozen=True)
class Sheet:
    id: str
    source: str
    closed: str | None
    proposals: tuple[Proposal, ...]


@dataclass(frozen=True)
class Finding:
    """What is wrong with a file, and where: `proposal[2].set[1]`, a proposal by its id where it has one."""
    where: str
    message: Message


@dataclass(frozen=True)
class Place:
    """Whose field a path names: `role` None — the record's own; `slot` — the number of a numbered role or an item."""
    role: str | None
    slot: int | None
    field: str


def place(path: str) -> Place:
    """A path of the interface's schema by its shape: `birth.day`, `father/given.original`,
    `godparent/2/given.original`, `members/3/age`, `members/3/person/given.original`. A number has one spelling, «2»
    (never «02»): another is no slot, and its path no field of any record."""
    head, slash, rest = path.partition("/")
    if not slash:
        return Place(None, None, path)
    number, more, field = rest.partition("/")
    return Place(head, int(number), field) if more and _SLOT.fullmatch(number) else Place(head, None, rest)


def at_slot(path: str, slot: int | None) -> str:
    """`path` in another slot of its role; as it is where it names none."""
    at = place(path)
    return path if at.slot is None or slot is None else f"{at.role}/{slot}/{at.field}"


def _writable(text: str) -> bool:
    """Whether a file can hold `text` and a page show it: no control character but a line's end and a tab, no half of a
    surrogate pair (JSON can carry both)."""
    return all(ch in "\n\r\t" or not (ch < " " or ch == "\x7f" or "\ud800" <= ch <= "\udfff") for ch in text)


class _Reader:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def bad(self, where: str, message: Message) -> None:
        self.findings.append(Finding(where, message))

    def table(self, value: object, where: str, allowed: frozenset[str]) -> Mapping[str, Any] | None:
        if not isinstance(value, dict):
            self.bad(where, t("proposals.not_table"))
            return None
        found: dict[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
        for key in found:
            if key not in allowed:
                self.bad(where, t("proposals.unknown_key", key=key))
        return found

    def rows(self, d: Mapping[str, Any], key: str, where: str) -> list[object]:
        value = d.get(key, [])
        if not isinstance(value, list):
            self.bad(where, t("proposals.not_array", key=key))
            return []
        return value  # pyright: ignore[reportUnknownVariableType]

    def text(self, d: Mapping[str, Any], key: str, where: str, *, empty: bool = False,
             most: int | None = None) -> str | None:
        value = d.get(key)
        if not isinstance(value, str) or not (empty or value.strip()):
            self.bad(where, t("proposals.not_text", key=key) if empty else t("proposals.text", key=key))
            return None
        if not _writable(value):
            self.bad(where, t("proposals.bad_text", key=key))
            return None
        if most is not None and len(value) > most:
            self.bad(where, t("proposals.too_long", key=key, most=most))
            return None
        return value

    def flag(self, d: Mapping[str, Any], key: str, where: str) -> bool:
        if key not in d:
            return False
        if d[key] is not True:
            self.bad(where, t("proposals.not_true", key=key))
        return True

    def date(self, d: Mapping[str, Any], key: str, where: str) -> str | None:
        value = d.get(key)
        try:
            if not isinstance(value, str) or datetime.date.fromisoformat(value).isoformat() != value:
                raise ValueError
            return value
        except ValueError:
            self.bad(where, t("proposals.bad_date", key=key, value=str(value)))
            return None

    def path(self, d: Mapping[str, Any], where: str) -> str | None:
        value = self.text(d, "path", where, most=MAX_PATH)
        if value is None:
            return None
        if not all(value.split("/")) or value != value.strip():
            self.bad(where, t("proposals.bad_path", path=value))
            return None
        return value

    def offered(self, d: Mapping[str, Any], where: str) -> tuple[str | None, bool]:
        """The `value`, or None for `clear = true`; and whether one of the two is there."""
        if ("value" in d) == ("clear" in d):
            self.bad(where, t("proposals.value_or_clear"))
            return None, False
        if "clear" in d:
            return None, self.flag(d, "clear", where)
        value = self.text(d, "value", where, most=MAX_VALUE)
        return value, value is not None

    def who(self, d: Mapping[str, Any], where: str) -> Who | None:
        if "who" not in d:
            return None
        n = len(self.findings)
        found = self.table(d["who"], f"{where}.who", _WHO_KEYS)
        if found is None:
            return None
        for key in PARTS:
            if key in found:
                self.text(found, key, f"{where}.who", empty=True, most=MAX_VALUE)
        number = found.get("number")
        if number is not None and (isinstance(number, bool) or not isinstance(number, int)):
            self.bad(f"{where}.who", t("proposals.not_number", key="number"))
        if len(self.findings) > n:
            return None
        return Who(found.get("given", ""), found.get("patronymic", ""), found.get("surname", ""), number)

    def set(self, value: object, where: str) -> Set | None:
        n = len(self.findings)
        d = self.table(value, where, _SET_KEYS)
        if d is None:
            return None
        path = self.path(d, where)
        was = self.text(d, "was", where, empty=True)
        offered, _ = self.offered(d, where)
        others = d.get("or", [])
        if not isinstance(others, list) or not all(isinstance(o, str) and o.strip() and _writable(o) for o in others):  # pyright: ignore[reportUnknownVariableType]
            self.bad(where, t("proposals.or_texts"))
            others = []
        if any(len(o) > MAX_VALUE for o in others):  # pyright: ignore[reportUnknownArgumentType, reportUnknownVariableType]
            self.bad(where, t("proposals.too_long", key="or", most=MAX_VALUE))
        if len(others) > MAX_OTHERS:  # pyright: ignore[reportUnknownArgumentType]
            self.bad(where, t("proposals.or_many", most=MAX_OTHERS))
        if others and offered is None:
            self.bad(where, t("proposals.or_clear"))
        if offered in others or len(set(others)) < len(others):  # pyright: ignore[reportUnknownArgumentType]
            self.bad(where, t("proposals.or_repeats"))
        if len(self.findings) > n or path is None or was is None:
            return None
        return Set(path, was, offered, tuple(others))  # pyright: ignore[reportUnknownArgumentType]

    def proposal(self, value: object, index: int, sheet: str, seen: set[str]) -> Proposal | None:
        n = len(self.findings)
        where = f"proposal[{index}]"
        d = self.table(value, where, _PROPOSAL_KEYS)
        if d is None:
            return None
        id_ = d.get("id")
        if not isinstance(id_, str) or not _ID.fullmatch(id_):
            self.bad(where, t("proposals.bad_id", id=str(id_)))
        elif id_ in seen:
            self.bad(where, t("proposals.id_twice", id=id_))
        else:
            seen.add(id_)
            where = id_
        record = self.text(d, "record", where, most=MAX_RECORD)
        why = self.text(d, "why", where, most=MAX_WHY)
        who = self.who(d, where)
        gone = self.flag(d, "gone", where)
        rows = self.rows(d, "set", where)
        if not rows:
            self.bad(where, t("proposals.no_set"))
        sets = [s for i, row in enumerate(rows, 1) if (s := self.set(row, f"{where}.set[{i}]")) is not None]
        comment: tuple[str, str] | None = None
        if "comment" in d and (c := self.table(d["comment"], f"{where}.comment", _COMMENT_KEYS)) is not None:
            path, was = self.path(c, f"{where}.comment"), self.text(c, "was", f"{where}.comment")
            comment = (path, was) if path is not None and was is not None else None
        paths = [s.path for s in sets]
        if len(set(paths)) < len(paths):
            self.bad(where, t("proposals.path_twice"))
        whose = {(place(p).role, place(p).slot) for p in (*paths, *([comment[0]] if comment else []))}
        if len(whose) > 1:
            self.bad(where, t("proposals.two_people"))
        if who is not None and whose == {(None, None)}:
            self.bad(where, t("proposals.who_of_record"))
        if len(self.findings) > n or not isinstance(id_, str) or record is None or why is None:
            return None
        return Proposal(sheet, id_, record, who, why, tuple(sets), comment, gone)

    def kept(self, value: object, index: int) -> Kept | None:
        n = len(self.findings)
        where = f"kept[{index}]"
        d = self.table(value, where, _KEPT_KEYS)
        if d is None:
            return None
        record, source = self.text(d, "record", where, most=MAX_RECORD), self.text(d, "from", where)
        path, at, who = self.path(d, where), self.date(d, "at", where), self.who(d, where)
        offered, _ = self.offered(d, where)
        gone = self.flag(d, "gone", where)
        if len(self.findings) > n or record is None or source is None or path is None or at is None:
            return None
        return Kept(record, who, path, offered, source, at, gone)


def _raw(path: Path, schema: str, r: _Reader) -> Mapping[str, Any] | None:
    """The file's table; None where it is not there, or (with a finding) cannot be read as `schema`."""
    try:
        raw = tomllib.loads(path.read_bytes().decode("utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        r.bad("", t("proposals.unreadable", error=str(error)))
        return None
    if raw.get("schema") != schema:
        r.bad("", t("proposals.schema", found=str(raw.get("schema")), wanted=schema))
        return None
    return raw


def read(rows: object, sheet: str) -> tuple[list[Proposal], list[Finding]]:
    """Proposals out of tables shaped as `[[proposal]]`'s, wherever they came from — a file's TOML, a request's JSON —,
    named under `sheet`. The ones a finding names are left out."""
    r = _Reader()
    seen: set[str] = set()
    found = [r.proposal(row, i, sheet, seen) for i, row in enumerate(r.rows({"proposal": rows}, "proposal", ""), 1)]
    return [p for p in found if p is not None], r.findings


def read_kept(rows: object) -> tuple[list[Kept], list[Finding]]:
    """Refusals out of tables shaped as `[[kept]]`'s, as `read` reads proposals."""
    r = _Reader()
    found = [r.kept(row, i) for i, row in enumerate(r.rows({"kept": rows}, "kept", ""), 1)]
    return [k for k in found if k is not None], r.findings


def load(folder: Path) -> tuple[Sheet | None, list[Finding]]:
    """`folder`'s `proposals.toml`; None without one, or where nothing of it can be read. The proposals a finding
    names are left out of the sheet."""
    r = _Reader()
    raw = _raw(folder / FILE, SCHEMA, r)
    if raw is None:
        return None, r.findings
    r.table(raw, "", _TOP_KEYS)
    if raw.get("id") != folder.name:
        r.bad("", t("proposals.sheet_id", id=str(raw.get("id")), folder=folder.name))
    source = r.text(raw, "source", "") or ""
    closed = r.date(raw, "closed", "") if "closed" in raw else None
    proposals, bad = read(raw.get("proposal", []), folder.name)
    return Sheet(folder.name, source, closed, tuple(proposals)), [*r.findings, *bad]


def load_kept(path: Path) -> tuple[list[Kept], list[Finding]]:
    """The refusals of a village's `kept.toml`; none without one."""
    r = _Reader()
    raw = _raw(path, KEPT_SCHEMA, r)
    if raw is None:
        return [], r.findings
    r.table(raw, "", frozenset({"schema", "kept"}))
    kept, bad = read_kept(raw.get("kept", []))
    return kept, [*r.findings, *bad]


def folders(proofsheets: Path) -> list[Path]:
    """The directories of `proofsheets` that hold proposals, by name."""
    return sorted(path.parent for path in proofsheets.glob(f"*/{FILE}"))


__all__ = ["FILE", "KEPT_FILE", "KEPT_SCHEMA", "MAX_OTHERS", "MAX_PATH", "MAX_RECORD", "MAX_VALUE", "MAX_WHY", "PARTS",
           "SCHEMA", "Finding", "Kept", "Place", "Proposal", "Set", "Sheet", "Who", "at_slot", "folders", "load",
           "load_kept", "place", "read", "read_kept"]
