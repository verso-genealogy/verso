"""Records by `r1` id, read from the records JSON export (`verso export-records`), and their quotes.

The export is `<root>/<village>/<YYYY>/<file>.json` beside `<village>/index.json` and the folds' `persons.json`
(`verso.core.records.PERSONS_FILE`, which holds no records and is passed by). It is read with `json` alone. The
village of an id is the BOOK's parish, not the directory: `RecordIndex.load` takes the directory's name.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verso.core.proofsheet.page import Quote
from verso.core.records import PERSONS_FILE
from verso.core.records.ids import ParsedId, parse
from verso.ru.messages import t

# The part of a book a record lies in: births 1, marriages 2, deaths 3; a roll and a name list are part 1 (the
# export's kind codes, `verso.ru.dsl.kinds`).
PART: Mapping[str, int] = {"birth": 1, "marriage": 2, "death": 3, "household": 1, "listed": 1}
# scans.toml's letters of the sex, from the id's `m`/`f`.
_GENDER = {"m": "м", "f": "ж"}  # i18n: content — the book's own words: мужской, женский
_MONTH_NAMES = {"january": t("forms.month.january.nom"), "february": t("forms.month.february.nom"),
                "march": t("forms.month.march.nom"), "april": t("forms.month.april.nom"),
                "may": t("forms.month.may.nom"), "june": t("forms.month.june.nom"),
                "july": t("forms.month.july.nom"), "august": t("forms.month.august.nom"),
                "september": t("forms.month.september.nom"), "october": t("forms.month.october.nom"),
                "november": t("forms.month.november.nom"), "december": t("forms.month.december.nom")}
_MONTHS = tuple(_MONTH_NAMES)
_EVENTS = {"birth": t("proofsheet.event.birth"), "baptism": t("proofsheet.event.baptism"),
           "marriage": t("proofsheet.event.marriage"), "death": t("proofsheet.event.death"),
           "burial": t("proofsheet.event.burial")}
_KINDS = {"birth": t("proofsheet.quote.kind.birth"), "marriage": t("proofsheet.quote.kind.marriage"),
          "death": t("proofsheet.quote.kind.death"), "household": t("proofsheet.quote.kind.household"),
          "listed": t("proofsheet.quote.kind.listed"), "divorce": t("proofsheet.quote.kind.divorce"),
          "card": t("proofsheet.quote.kind.card")}
_ROLES = {"child": t("proofsheet.role.child"), "father": t("proofsheet.role.father"),
          "mother": t("proofsheet.role.mother"), "godparent": t("proofsheet.role.godparent"),
          "priest": t("proofsheet.role.priest"), "deacon": t("proofsheet.role.deacon"),
          "dyachok": t("proofsheet.role.dyachok"), "sexton": t("proofsheet.role.sexton"),
          "groom": t("proofsheet.role.groom"), "bride": t("proofsheet.role.bride"),
          "deceased": t("proofsheet.role.deceased"), "husband": t("proofsheet.role.husband"),
          "wife": t("proofsheet.role.wife"), "witness": t("proofsheet.role.witness"),
          "member": t("proofsheet.role.member"), "relative": t("proofsheet.role.relative"),
          "person": t("proofsheet.role.person")}


class RecordsMissing(Exception):
    """The records export is not there."""


@dataclass(frozen=True)
class RecordRef:
    id: str
    village: str            # the book's parish, as the id names it
    shelfmark: str
    year: int | None
    kind: str
    part: int
    number: int | str | None
    gender: str             # the sex letter of scans.toml, or ""
    page: str | None        # the record's own written page, else its page run's
    person: str | None      # the role slot of a persona id (`child`, `godparent1`)


@dataclass(frozen=True)
class _Entry:
    ref: RecordRef
    node: Mapping[str, Any]


def _split_token(token: str | None) -> tuple[str, int | str | None]:
    if not token:
        return "", None
    prefix = token[0] if token[0] in _GENDER else ""
    rest = token[len(prefix):]
    if rest.isdigit():
        return _GENDER.get(prefix, ""), int(rest)
    if not rest or rest.startswith("_"):
        return _GENDER.get(prefix, ""), None
    return _GENDER.get(prefix, ""), rest


def _ref(parsed: ParsedId, record_id: str, page: str | None, person: str | None) -> RecordRef:
    gender, number = _split_token(parsed.token)
    return RecordRef(record_id, parsed.village, parsed.shelfmark, parsed.year, parsed.kind,
                     PART.get(parsed.kind, 0), number, gender, page, person)


class RecordIndex:
    """Every record of a village's export by its id."""

    def __init__(self, entries: Mapping[str, _Entry], skipped: Mapping[str, str] | None = None) -> None:
        self._entries = entries
        self.skipped: Mapping[str, str] = dict(skipped or {})   # DSL file -> why the export left it out

    @classmethod
    def load(cls, root: Path, village: str) -> RecordIndex:
        base = Path(root) / village
        if not (base / "index.json").is_file():
            raise RecordsMissing(str(t("proofsheet.records.missing", village=village)))
        try:
            return cls._read(base)
        except (OSError, ValueError, AttributeError, TypeError) as error:   # JSONDecodeError is a ValueError
            raise RecordsMissing(str(t("proofsheet.records.unreadable", file=str(base), error=str(error)))) from None

    @classmethod
    def _read(cls, base: Path) -> RecordIndex:
        index = json.loads((base / "index.json").read_text(encoding="utf-8"))
        entries: dict[str, _Entry] = {}
        for path in sorted(base.glob("*/*.json")):
            if path.name == PERSONS_FILE or not path.parent.name.isdigit():
                continue
            document = json.loads(path.read_text(encoding="utf-8"))
            for doc in document.get("documents", ()):
                for run in doc.get("pages", ()):
                    for record in run.get("records", ()):
                        if "id" not in record:
                            raise ValueError(str(t("proofsheet.records.no_id", file=str(path))))
                        page = (record.get("written") or {}).get("page") or run.get("page")
                        entries[record["id"]] = _Entry(
                            _ref(parse(record["id"]), record["id"], page, None), record)
        return cls(entries, index.get("skipped"))

    def get(self, id: str) -> RecordRef | None:
        found = self._lookup(id)
        return found[0] if found else None

    def node(self, id: str) -> Mapping[str, Any] | None:
        """The record `id` as the export wrote it; None for no record's id (a persona's is none)."""
        entry = self._entries.get(id)
        return entry.node if entry is not None else None

    def _lookup(self, id: str) -> tuple[RecordRef, Mapping[str, Any], str | None] | None:
        entry = self._entries.get(id)
        if entry is not None:
            return entry.ref, entry.node, None
        record_id, slash, slot = id.rpartition("/")
        entry = self._entries.get(record_id) if slash else None
        if entry is None:
            return None
        if not any(p.get("id") == id for p in entry.node.get("persons", ())):
            return None
        return _with_person(entry.ref, slot), entry.node, id

    def quote(self, ids: Sequence[str], roles: Sequence[str] = ()) -> Quote:
        headers: list[str] = []
        lines: list[tuple[str, str]] = []
        for id_ in ids:
            found = self._lookup(id_)
            if found is None:
                raise LookupError(str(t("proofsheet.records.unknown", id=id_)))
            ref, node, persona = found
            headers.append(_header(ref))
            lines.extend(_lines(node, persona, roles))
        return Quote(header="; ".join(headers), lines=tuple(lines))


def _with_person(ref: RecordRef, slot: str) -> RecordRef:
    return RecordRef(ref.id, ref.village, ref.shelfmark, ref.year, ref.kind, ref.part, ref.number, ref.gender,
                     ref.page, slot)


def _number_text(ref: RecordRef) -> str:
    if ref.number is None:
        return ""
    return f"{ref.gender}{ref.number}"


def _header(ref: RecordRef) -> str:
    kind = str(_KINDS[ref.kind]) if ref.kind in _KINDS else ref.kind
    head = str(t("proofsheet.quote.header", kind=kind, year=ref.year if ref.year is not None else "")).strip()
    if ref.number is not None:
        head += " " + str(t("proofsheet.quote.number", number=_number_text(ref)))
    if ref.page:
        head += ", " + str(t("proofsheet.quote.page", page=ref.page))
    return head


def _date(value: Any) -> str:
    """«09.10», «09.10.1818»; a date of which the book gives no day is its month by name, «октябрь» — a bare «10»
    would read as a day."""
    if not isinstance(value, Mapping):
        return ""
    day, month, year = value.get("day"), value.get("month"), value.get("year")
    if day is None:
        name = str(_MONTH_NAMES[month]) if month in _MONTH_NAMES else str(month or "")
        return f"{name} {year or ''}".strip()
    text = f"{day:02d}" if isinstance(day, int) else str(day)
    if month in _MONTHS:
        text += f".{_MONTHS.index(month) + 1:02d}"
    elif month:
        text += f" {month}"
    if year:
        text += f".{year}"
    return text


def _person_text(person: Mapping[str, Any]) -> str:
    status = (person.get("written") or {}).get("status") or {}  # what the book wrote, never the library's default
    text = status.get("text") if isinstance(status, Mapping) else None
    label = str(person.get("label", ""))
    return f"{label}, {text}" if text else label


def _role_label(role: str) -> str:
    return str(_ROLES[role]) if role in _ROLES else role


def _lines(node: Mapping[str, Any], persona: str | None, roles: Sequence[str]) -> list[tuple[str, str]]:
    """The persona lines; with `roles` given (or a persona id) only those, with no dates and no comment."""
    lines: list[tuple[str, str]] = []
    for person in node.get("persons", ()):
        if persona is not None and person.get("id") != persona:
            continue
        role = str(person.get("role", ""))
        if roles and persona is None and role not in roles:
            continue
        lines.append((_role_label(role), _person_text(person)))
    if persona is None and not roles:
        written = node.get("written") or {}
        for event, label in _EVENTS.items():
            date = _date(written.get(event))
            if date:
                lines.append((str(label), date))
        if written.get("comment"):
            lines.append((str(t("proofsheet.quote.comment")), str(written["comment"])))
    return lines


__all__ = ["PART", "RecordIndex", "RecordRef", "RecordsMissing"]
