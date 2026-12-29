"""Familio's submission file of one revision roll (ревизская сказка), by their **РС** template.

A roll's file is not a metric book's: one sheet of people, a row each, and two years said once for the whole sheet —
the previous revision's in `V3`, the roll's own in `Z3` — which every age of a column is counted from. So a file holds
one case of one year, and `collect_roll` refuses what is more.

* **Domain** (pure): `collect_roll` — the census sets of a village → a `Roll`: its rows, what was left out of them and
  what is worth a look before the file is sent (`Doubts`); `roll_location_rows` — the rows of the `location` sheet.
* **Infrastructure**: `read_roll_locations`, `read_roll_about` (a village's curated files) and `FamilioRollWriter`.

What Familio makes of a cell decides several rules here. It reckons a birth year from the roll's year and the current
age, else from the previous ones: a man gone before the roll, whose current column only repeats the previous one, would
be born a whole revision later — his current age is written as a dash. It takes a person with no previous age and no
reason of arrival for one born here since the last revision (`Doubts.women_as_born_here`).
"""
from __future__ import annotations

import csv
import json
import re
import warnings
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from verso.core.ratchet import unreviewed
from verso.ru.ages import age_number, split_age
from verso.ru.census_revisions import prev_revision_year
from verso.ru.dsl.records.census import CensusHousehold, CensusMember, CensusRecords, CensusRole
from verso.ru.exporters.familio_layout import build_roll_workbook, load_roll_layout
from verso.ru.exporters.familio_spravochnik import (
    FamilioTemplateWriter, LocationRow, _apply_row_styles, _capture_row_styles, _coerce, _own_link, _put,
    full_location_formula)
from verso.ru.gender import Gender
from verso.ru.messages import t
from verso.ru.naming.genitive import genitive_person_name

if TYPE_CHECKING:
    from openpyxl.workbook.workbook import Workbook

type Cell = str | int | float | None

# The columns of the record sheet, in the template's order (A–AF).
COLUMNS: tuple[str, ...] = (
    "seq", "archive", "fund", "inventory", "case", "page", "previous_household", "household", "place", "status",
    "landlord", "number", "surname", "name", "patronymic", "relation", "relation_number", "gender", "origin",
    "arrival_reason", "arrival_year", "previous_age", "birth_day", "birth_month", "birth_year", "age",
    "departure_reason", "departure_year", "destination", "reckoned_year", "note", "comment")
DATA_START_ROW = 4                          # rows 1–3 the headers, the years in the third
_LOCATION_START_ROW = 4                     # rows 1–2 the headers, row 3 the template's spacer
_PREVIOUS_YEAR_CELL, _YEAR_CELL = "V3", "Z3"
_DASH = "-"                                 # «Нет возраста — ставим прочерк»

REVISION = "ревизия"  # i18n: content — the record type of a revision roll
_HEAD = "глава"  # i18n: content — what the template calls the head of a household; it colours the row by the word
_UNREAD_AGE = "возраст в документе не прочитан"  # i18n: content — the compiler's comment, a cell of the file
_AGE_IN_BOOK = "возраст в документе"  # i18n: content — the compiler's comment, a cell of the file
_AGE = "возраст"  # i18n: content — the compiler's comment, a cell of the file
_PREVIOUS_AGE = "возраст по прошлой ревизии"  # i18n: content — the compiler's comment, a cell of the file
_NAME_IN_BOOK = "ФИО в документе"  # i18n: content — the compiler's comment, a cell of the file

# A child's age against the parent's: closer than this is worth a look (Familio's own check).
PARENT_MIN = 13
# How far the two ages of a member may stand from the years between the revisions: a birthday between the two days.
AGE_GAP_TOLERANCE = 1

# «прошлая РС: 0.5 лет» — the previous revision's age, written in the comment.
_PREVIOUS_IN_COMMENT = re.compile(
    r"прошлая РС:\s*(?P<age>\?|[\d.,/½¼¾⅓⅔]+(?:\s*(?:нед|мес|дн)[а-я]*)?)(?:\s*(?:лет|года|год)\b)?")  # i18n: content — the comment words the DSL writes
# A place's name may carry the year of the division it is said of («X 1723»): the file writes the name.
_DIVISION_YEAR = re.compile(r"\s+\d{4}$")

# Roles whose own surname is the maiden one: an unmarried daughter goes by it.
_DAUGHTERS = frozenset({CensusRole.DAUGHTER, CensusRole.GRANDDAUGHTER, CensusRole.FOSTER_DAUGHTER})


class RollRefused(ValueError):
    """What was asked for is no single roll: the message says what is there instead."""


@dataclass(frozen=True)
class At:
    """Where a member stands in the roll: the leaf, the household's number, the member's."""

    page: str
    household: str
    number: int


@dataclass(frozen=True)
class Doubts:
    """What of a roll is worth a look before its file is sent. None of it stops the file."""

    parents: tuple[tuple[At, At, int], ...] = ()    # parent, child, years between them where fewer than PARENT_MIN
    gaps: tuple[tuple[At, int, int], ...] = ()      # member, the two ages' difference, the years between the revisions
    women_as_born_here: int = 0                     # no previous age and no reason of arrival
    wives_as_born_here: int = 0                     # of them the wives
    no_relation: int = 0                            # neither the head nor anyone's relative by the record
    unknown_statuses: tuple[tuple[str, int], ...] = ()      # statuses no constant of the catalog has: no landlord
    unnamed_landlords: tuple[str, ...] = ()         # landlords by key, whose statuses are here and whose names are not
    repeated_households: tuple[str, ...] = ()       # numbers two households of the file share


@dataclass(frozen=True)
class Roll:
    """One case of one year, ready to be written: the rows by `COLUMNS`, and what was said of the rest."""

    village: str
    year: int
    previous_year: int | None
    archive: str
    fund: str
    inventory: str
    case: str
    rows: tuple[tuple[Cell, ...], ...]
    households: int
    left_out: int                       # households not proofread
    hidden: int                         # members the book does not hold
    ages_dropped: int                   # current ages of the departed that only repeat the previous ones
    doubts: Doubts = field(default=Doubts())

    @property
    def shelfmark(self) -> str:
        return f"{self.fund}-{self.inventory}-{self.case}"

    def column(self, name: str) -> list[Cell]:
        index = COLUMNS.index(name)
        return [row[index] for row in self.rows]

    def places(self) -> list[str]:
        """Every place the rows name — the roll's, where one came from, where one went —, each once: the roll's own
        first, then in the order met."""
        origins, destinations = self.column("origin"), self.column("destination")
        named = [*self.column("place")[:1], *(p for pair in zip(origins, destinations, strict=True) for p in pair)]
        return list(dict.fromkeys(str(p) for p in named if p))


def _is_revision(book: CensusRecords) -> bool:
    """A revision roll: neither a confession list nor another count of people (the census of 1897 names its
    document)."""
    return book.record_type == REVISION and book.document_type is None


def _case_of(book: CensusRecords, household: CensusHousehold) -> tuple[str, str, str, str]:
    return (book.archive, str(book.fund), str(book.inventory), str(household.case or book.case))


def _first_leaf(book: CensusRecords) -> int:
    """The leaf a set begins at, for sets of one case to go as the case does; a set that says none goes last."""
    for household in book.households:
        found = re.match(r"\d+", str(household.page or ""))
        if found:
            return int(found[0])
    return 10 ** 9


def _numbered(book: CensusRecords) -> Iterable[tuple[str, CensusHousehold]]:
    """The households with the number each is cited by: its own, else its place among those that have none."""
    index = 0
    for household in book.households:
        if not household.family_id:
            index += 1
        yield str(household.family_id or index), household


def _previous_year(book: CensusRecords) -> int | None:
    written = book.prev_revision_year
    return written if written is not None and written < book.year else prev_revision_year(book.year)


def _place(name: str | None, names: Mapping[str, str]) -> str:
    place = _DIVISION_YEAR.sub("", name.strip()) if name else ""
    return names.get(place, place)


def _same_age(a: object, b: object) -> bool:
    return a is not None and str(a).strip() == str(b).strip()


def _number(value: float) -> int | float:
    value = float(value)
    return int(value) if value.is_integer() else value


def age_cell(age: object) -> tuple[int | float | str, str | None]:
    """An age as the file writes it, and what the comment must keep of the book's own words: years as a number; months,
    weeks and days as a part of a year, the words kept; an age not written or not read a dash."""
    text = "" if age is None else str(age).strip()
    if text in ("", _DASH):
        return _DASH, None
    if text == "?":
        return _DASH, _UNREAD_AGE
    plain = age_number(text)
    if plain is not None:
        return _number(plain), None
    slots = split_age(text)
    parts = [age_number(slot) if slot else 0 for slot in slots]
    numbers = [part for part in parts if part is not None]
    if len(numbers) < len(parts):
        return _DASH, f"{_AGE_IN_BOOK}: {text}"
    years = sum(part / unit for part, unit in zip(numbers, (1, 12, 52, 365), strict=True))
    return _number(round(years, 2)), f"{_AGE_IN_BOOK}: {text}" if any(numbers[1:]) else None


def _previous_age(m: CensusMember) -> tuple[object, str]:
    """A member's previous age and the comment without it: the age may stand there alone («прошлая РС: 0.5 лет»)."""
    comment = m.comment or ""
    if m.previous_age is not None:
        return m.previous_age, comment
    found = _PREVIOUS_IN_COMMENT.search(comment)
    if found is None:
        return None, comment
    return found["age"].rstrip(".,"), comment[:found.start()] + comment[found.end():]


def _comment(m: CensusMember, notes: Sequence[str | None], said: str) -> str | None:
    """The compiler's comment: the name as the book writes it, where the file writes it otherwise; the ages' words; the
    record's own comment. The reasons an age was put down to the scribe stay out: they are the researcher's."""
    p = m.person
    written = " ".join(part for part in (p.name_orig, p.patr_orig, p.last_name) if part)
    modern = " ".join(part for part in (_given(m), p.patr_modern, p.last_name_modern if p.last_name else None) if part)
    parts = [f"{_NAME_IN_BOOK}: {written}" if written and written != modern else None, *notes]
    said = said.strip(" ;,.")
    if said and said not in {str(age).strip() for age in (m.age, m.previous_age)}:
        parts.append(said)
    return "; ".join(part.strip(" ;.") for part in parts if part) or None


def _given(m: CensusMember) -> str | None:
    return m.person.get_canonical_name() or m.person.name_modern


def _surname(m: CensusMember) -> str | None:
    p = m.person
    return p.last_name_modern or (p.birth_last_name_modern if m.role in _DAUGHTERS else None)


def _relation(m: CensusMember, target: CensusMember | None) -> tuple[str | None, int | None]:
    """The relation and the number of whom it is to. One the book does not hold has no number: the relation names
    them («сын Ивана Петровича»)."""
    if m.role is None:
        return None, None
    if m.role == CensusRole.HEAD:
        return _HEAD, None
    if target is None:
        return str(m.role), None
    if target.is_hidden():
        return f"{m.role} {genitive_person_name(target.person)}".strip(), None
    return str(m.role), target.number


@dataclass(frozen=True)
class _Aged:
    """A visible member and the two ages its row writes."""

    member: CensusMember
    at: At
    previous: int | float | str
    current: int | float | str

    def born(self, year: int, previous_year: int | None) -> float | None:
        if not isinstance(self.current, str):
            return year - self.current
        if not isinstance(self.previous, str) and previous_year is not None:
            return previous_year - self.previous
        return None


def _between(parent: _Aged, child: _Aged, year: int, previous_year: int | None) -> float | None:
    """The years between two members' births — by one column where one ages both, as they were counted on one day."""
    for old, young in ((parent.current, child.current), (parent.previous, child.previous)):
        if not isinstance(old, str) and not isinstance(young, str):
            return old - young
    born, later = parent.born(year, previous_year), child.born(year, previous_year)
    return later - born if born is not None and later is not None else None


def _parentage(household: Mapping[int, _Aged], head: CensusMember | None) -> Iterable[tuple[_Aged, _Aged]]:
    """(parent, child) of a household by what the roll says: a son or a daughter of someone, someone's father or
    mother, and the parent a member names."""
    seen: set[tuple[int, int]] = set()
    for aged in household.values():
        m = aged.member
        ref = m.ref_member if m.ref_member is not None else (head.number if head is not None else None)
        pairs: list[tuple[int | None, int | None]] = [(m.parent_member, m.number)]
        if m.role in (CensusRole.SON, CensusRole.DAUGHTER):
            pairs.append((ref, m.number))
        elif m.role in (CensusRole.FATHER, CensusRole.MOTHER):
            pairs.append((m.number, ref))
        for parent, child in pairs:
            if parent is None or child is None or parent == child or (parent, child) in seen:
                continue
            if parent in household and child in household:
                seen.add((parent, child))
                yield household[parent], household[child]


def landlords_by_status(catalog: Mapping[str, object], owners: Iterable[str]) -> dict[str, str | None]:
    """Each status of the catalog (constant → status) by its text: which of the landlords' keys (`owners`) its constant
    begins with, word for word and the longest, None for a status of no landlord."""
    known = set(owners)
    found: dict[str, str | None] = {}
    for constant, status in catalog.items():
        words = constant.split("_")
        beginnings = ("_".join(words[:n]) for n in range(len(words), 0, -1))
        owner = next((key for key in beginnings if key in known), None)
        if found.get(str(status)) is None:
            found[str(status)] = owner
    return found


def collect_roll(record_sets: Iterable[object], *, village: str, year: int, case: str | None = None,
                 reviewed_only: bool = True, archives: Mapping[str, str] = MappingProxyType({}),
                 statuses: Mapping[str, str | None] | None = None,
                 landlords: Mapping[str, str] = MappingProxyType({}),
                 owners: Iterable[str] = (), names: Mapping[str, str] = MappingProxyType({})) -> Roll:
    """The rows of `village`'s roll of `year` — of `case` («фонд-опись-дело») where the year has several.

    `archives`: an archive's name in Familio's list by the name the records write. `statuses`: a status's text → the key
    of the landlord its constant names, None for a constant of no landlord; `landlords`: a landlord's name by that key —
    the landlord is read off these, never off the words of a status. `owners`: the keys known to be landlords', to say
    whose name is wanting. `names`: what a place was called in the roll's day, by the name the records write."""
    books: list[CensusRecords] = []
    others = False                      # the year's counts of people that are no revision
    for record_set in record_sets:
        if not isinstance(record_set, CensusRecords) or record_set.village != village or record_set.year != year:
            continue
        if not _is_revision(record_set):
            others = True
        elif all(record_set is not book for book in books):
            books.append(record_set)
    if not books:
        raise RollRefused(str(t("cli.familio_spravochnik.roll_not_revision", village=village, year=year) if others
                              else t("cli.familio_spravochnik.roll_none", village=village, year=year)))
    found: dict[tuple[str, str, str, str], int] = {}
    for book in books:
        for household in book.households:
            key = _case_of(book, household)
            found[key] = found.get(key, 0) + 1
    listed = ", ".join(f"{'-'.join(key[1:])} ({count})" for key, count in found.items())
    if case is not None:
        found = {key: count for key, count in found.items() if "-".join(key[1:]) == case}
        if not found:
            raise RollRefused(str(t("cli.familio_spravochnik.roll_no_case", case=case, village=village, year=year,
                                    cases=listed)))
    if len(found) > 1:
        raise RollRefused(str(t("cli.familio_spravochnik.roll_cases", village=village, year=year, cases=listed)))
    (wanted,) = found
    books = sorted((b for b in books if any(_case_of(b, h) == wanted for h in b.households)), key=_first_leaf)
    previous_years = {_previous_year(book) for book in books}
    if len(previous_years) > 1:
        raise RollRefused(str(t("cli.familio_spravochnik.roll_previous_years", case="-".join(wanted[1:]),
                                years=", ".join(str(y) for y in sorted(previous_years, key=lambda y: y or 0)))))
    (previous_year,) = previous_years
    between = year - previous_year if previous_year is not None else None

    archive, place = archives.get(wanted[0], wanted[0]), _place(village, names)
    rows: list[tuple[Cell, ...]] = []
    left_out = hidden = dropped = women = wives = no_relation = households = 0
    parents: list[tuple[At, At, int]] = []
    gaps: list[tuple[At, int, int]] = []
    unknown: Counter[str] = Counter()
    unnamed: dict[str, None] = {}
    numbers: Counter[str] = Counter()
    known_owners = set(owners)
    for book in books:
        for cited, household in _numbered(book):
            if _case_of(book, household) != wanted:
                continue
            if reviewed_only and unreviewed(household):
                left_out += 1
                continue
            households += 1
            numbers[cited] += 1
            by_number = {m.number: m for m in household.members}
            head = next((m for m in household.members if m.role == CensusRole.HEAD), None)
            aged: dict[int, _Aged] = {}
            for m in household.members:
                if m.is_hidden():
                    hidden += 1
                    continue
                p = m.person
                stated, said = _previous_age(m)
                current = m.age
                if m.departure_year is not None and _same_age(current, stated):
                    current = None
                    dropped += 1
                previous, previous_note = age_cell(stated)
                now, note = age_cell(current)
                if previous_note is not None:
                    previous_note = previous_note.replace(_AGE, _PREVIOUS_AGE, 1)
                target = by_number.get(m.ref_member) if m.ref_member is not None else head
                relation, relation_number = _relation(m, target)
                no_relation += relation is None
                at = At(str(household.page or ""), cited, m.number)
                aged[m.number] = _Aged(m, at, previous, now)
                status = str(p.status) if p.status else ""
                owner = statuses.get(status) if statuses is not None else None
                if status and statuses is not None and status not in statuses:
                    unknown[status] += 1
                if owner is not None and owner in known_owners and owner not in landlords:
                    unnamed.setdefault(owner, None)
                if p.gender == Gender.FEMALE and previous == _DASH and not m.arrival_reason:
                    women += 1
                    wives += m.role == CensusRole.WIFE
                if between is not None and not isinstance(previous, str) and not isinstance(now, str) \
                        and m.source_age_error is None and m.previous_age_error is None \
                        and abs(int(now) - int(previous) - between) > AGE_GAP_TOLERANCE:
                    gaps.append((at, int(now) - int(previous), between))
                dated = m.birth_day is not None or m.birth_month is not None     # a year alone was reckoned
                values: dict[str, Cell] = {
                    "seq": len(rows) + 1, "archive": archive, "fund": wanted[1], "inventory": wanted[2],
                    "case": wanted[3], "page": at.page, "household": cited, "place": place, "status": status,
                    "landlord": landlords.get(owner) if owner is not None else None, "number": m.number,
                    "surname": _surname(m), "name": _given(m), "patronymic": p.patr_modern, "relation": relation,
                    "relation_number": relation_number, "gender": p.gender.value if p.gender else None,
                    "origin": _place(m.origin, names) or None, "arrival_reason": m.arrival_reason, "arrival_year": m.arrival_year,
                    "previous_age": previous,
                    "birth_day": m.birth_day, "birth_month": int(m.birth_month) if m.birth_month is not None else None,
                    "birth_year": m.birth_year if dated else None, "age": now,
                    "departure_reason": m.departure_reason, "departure_year": m.departure_year,
                    "destination": _place(m.destination, names) or None, "note": household.comment,
                    "comment": _comment(m, (previous_note, note), said)}
                rows.append(tuple(values.get(column) for column in COLUMNS))
            for parent, child in _parentage(aged, head):
                if any(x.member.source_age_error is not None for x in (parent, child)):
                    continue                # the ages were read again and put down to the scribe
                years = _between(parent, child, year, previous_year)
                if years is not None and years < PARENT_MIN:
                    parents.append((parent.at, child.at, int(years // 1)))
    if not rows:
        raise RollRefused(str(t("cli.familio_spravochnik.roll_none", village=village, year=year))
                          + (" — " + str(t("cli.familio_spravochnik.only_unreviewed", count=left_out))
                             if left_out else ""))
    if previous_year is None and any(isinstance(row[COLUMNS.index("previous_age")], (int, float)) for row in rows):
        raise RollRefused(str(t("cli.familio_spravochnik.roll_no_previous", village=village, year=year)))
    return Roll(village=village, year=year, previous_year=previous_year, archive=archive, fund=wanted[1],
                inventory=wanted[2], case=wanted[3], rows=tuple(rows), households=households, left_out=left_out,
                hidden=hidden, ages_dropped=dropped,
                doubts=Doubts(parents=tuple(parents), gaps=tuple(gaps), women_as_born_here=women,
                              wives_as_born_here=wives, no_relation=no_relation,
                              unknown_statuses=tuple(unknown.most_common()), unnamed_landlords=tuple(unnamed),
                              repeated_households=tuple(n for n, count in numbers.items() if count > 1)))


# ---------------------------------------------------------------------------------------------------------------------
# The places
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class DatedLocation:
    """A curated `location` row and the years its region and district held (both ends in; None — open); `name` — what
    the place was called then, where not as the records write it."""

    row: LocationRow
    name: str = ""
    since: int | None = None
    until: int | None = None

    def holds(self, year: int) -> bool:
        return (self.since is None or self.since <= year) and (self.until is None or year <= self.until)


def read_roll_locations(path: Path) -> list[DatedLocation] | None:
    """A curated `location_rs.csv`: `location.csv`'s columns — the region, the district and the volost as the sheet is
    to write them — and `from`, `to`, the years they held, and `name`, what the place was called then; a place may have
    a row for each time. None without the file."""
    if not path.exists():
        return None

    def year(row: Mapping[str, str | None], key: str) -> int | None:
        text = (row.get(key) or "").strip()
        return int(text) if text else None

    with path.open(encoding="utf-8", newline="") as f:
        return [DatedLocation(LocationRow(*((r.get(key) or "").strip() for key in
                                            ("place", "type", "region", "district", "volost", "link"))),
                              (r.get("name") or "").strip(), year(r, "from"), year(r, "to"))
                for r in csv.DictReader(f) if (r.get("place") or "").strip()]


def names_in(dated: Sequence[DatedLocation], year: int) -> dict[str, str]:
    """What the places were called in `year`, by the name the records write — those called otherwise."""
    held = {d.row.place: d.name for d in reversed(dated) if d.holds(year)}      # the first row that holds is the one
    return {place: name for place, name in held.items() if name}


def roll_location_rows(places: Iterable[str], year: int, *, dated: Sequence[DatedLocation] = (),
                       curated: Sequence[LocationRow] = (),
                       known: Callable[[str], LocationRow | None] = lambda place: None) -> list[LocationRow]:
    """The `location` rows of the places a roll names, theirs alone and in their order. The region, the district and
    the volost are those of the roll's year, so only a dated row that holds in it says them; from the metric books' rows
    (`curated`) and the places dictionary (`known`), which are of another time, come the type and the link."""
    undated = {row.place: row for row in curated}
    recorded = {name: place for place, name in names_in(dated, year).items()}
    rows: list[LocationRow] = []
    for written in places:
        place = recorded.get(written, written)
        row = next((d.row for d in dated if d.row.place == place and d.holds(year)),
                   LocationRow(place, "", "", "", "", ""))
        for other in (undated.get(place), known(place)):
            if other is not None:
                row = replace(row, type=row.type or other.type, link=row.link or other.link)
        rows.append(replace(row, place=written))
    return rows


# ---------------------------------------------------------------------------------------------------------------------
# The about sheet
# ---------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class RollAbout:
    """What the `about` sheet says of a roll beyond its shelfmark, as the compiler words it."""

    spravochnik_name: str = ""
    description: str = ""
    author: str = ""                    # in the instrumental: «кем»
    author_familio_url: str = ""
    author_telegram: str = ""
    book_name: str = ""
    settlement: str = ""
    estate: str = ""
    landlord: str = ""

    def blank(self) -> list[str]:
        """The keys of `about_rs.json` a справочник cannot do without that say nothing here."""
        return [key for key in ("spravochnik_name", "description", "author_instrumental", "book_name", "settlement")
                if not getattr(self, _ABOUT_KEYS[key])]


_ABOUT_KEYS: dict[str, str] = {
    "spravochnik_name": "spravochnik_name", "description": "description", "author_instrumental": "author",
    "author_familio_url": "author_familio_url", "author_telegram": "author_telegram", "book_name": "book_name",
    "settlement": "settlement", "estate": "estate", "landlord": "landlord"}


def roll_about_of(data: Mapping[str, Any], roll: Roll) -> RollAbout:
    """The values a mapping holds — `about_rs.json`'s keys —, those of its `cases` table for the roll's own case
    («фонд-опись-дело») over the common ones; `{village}` and `{year}` are put in."""
    of_case = data.get("cases", {}).get(roll.shelfmark, {})
    unknown = sorted((set(data) - {"cases"} | set(of_case)) - set(_ABOUT_KEYS))
    if unknown:
        raise RollRefused(str(t("cli.familio_spravochnik.roll_about_key", key=unknown[0],
                                keys=", ".join(_ABOUT_KEYS))))
    said = {**data, **of_case}
    return RollAbout(**{name: str(said.get(key, "")).replace("{village}", roll.village).replace("{year}", str(roll.year))
                        for key, name in _ABOUT_KEYS.items()})


def read_roll_about(path: Path, roll: Roll) -> RollAbout | None:
    """A village's `about_rs.json` (`roll_about_of`); None without the file."""
    if not path.exists():
        return None
    return roll_about_of(json.loads(path.read_text(encoding="utf-8")), roll)


# The rows of `about` the writer fills: the general ones in column D, the case's own in column B.
_ABOUT_COLUMN, _CASE_COLUMN = 4, 2
CONSENT_ROWS = (35, 36, 37)


# ---------------------------------------------------------------------------------------------------------------------
# The workbook
# ---------------------------------------------------------------------------------------------------------------------

def birth_year_formula(row: int) -> str:
    """The template's reckoning of a birth year, which takes a dash for no age: by the current age, else by the
    previous one."""
    return (f'=IFERROR((ROUNDDOWN((IF(ISNUMBER(Z{row}),$Z$3-Z{row},'
            f'IF(ISNUMBER(V{row}),$V$3-V{row},""))),0)),"")')


class FamilioRollWriter:
    """Write a roll into Familio's РС template, or — with no `template_path` — into the workbook the library builds of
    its layout. The template's lists, colours, formulas and consents stay; its sample rows go."""

    def __init__(self, template_path: Path | None = None):
        self.template_path = template_path

    def write(self, roll: Roll, out_path: Path, location_rows: Sequence[LocationRow],
              about: RollAbout | None = None) -> Path:
        from openpyxl import load_workbook

        if self.template_path is None:
            wb = build_roll_workbook()
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")         # the lists openpyxl does not read: spliced back below
                wb = load_workbook(self.template_path)
        self._write_rows(wb, roll)
        self._write_location(wb, location_rows)
        self._write_about(wb, roll, about or RollAbout())
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(out_path)
        if self.template_path is not None:
            FamilioTemplateWriter._preserve_data_validations(self.template_path, out_path)
        return out_path

    @staticmethod
    def _write_rows(wb: Workbook, roll: Roll) -> None:
        ws = wb[load_roll_layout().sheet.title]
        last = ws.max_row
        styles = _capture_row_styles(ws, DATA_START_ROW)
        for merged in [m for m in ws.merged_cells.ranges if m.min_row >= DATA_START_ROW]:
            ws.unmerge_cells(str(merged))
        for r in range(DATA_START_ROW, last + 1):
            for c in range(1, len(COLUMNS) + 1):
                ws.cell(r, c).value = None
                ws.cell(r, c).hyperlink = None
        ws[_PREVIOUS_YEAR_CELL] = roll.previous_year
        ws[_YEAR_CELL] = roll.year
        shelfmark = {COLUMNS.index(name) + 1 for name in ("fund", "inventory", "case", "page", "household")}
        for offset, row in enumerate(roll.rows):
            r = DATA_START_ROW + offset
            for c, value in enumerate(row, start=1):
                if value is None or value == "":
                    continue
                if isinstance(value, float):
                    ws.cell(r, c, value)
                else:
                    _put(ws, r, c, _coerce(value) if c in shelfmark and isinstance(value, str) else value)
            ws.cell(r, COLUMNS.index("reckoned_year") + 1, birth_year_formula(r))
            if r > last:
                _apply_row_styles(ws, r, offset, styles)
        FamilioTemplateWriter._extend_conditional_formatting(ws, last, DATA_START_ROW + len(roll.rows) - 1)

    @staticmethod
    def _write_location(wb: Workbook, rows: Sequence[LocationRow]) -> None:
        ws = wb[load_roll_layout().location.title]
        last = ws.max_row
        styles = _capture_row_styles(ws, _LOCATION_START_ROW)
        inputs = (1, 2, 3, 4, 5, 8)
        for r in range(3, last + 1):
            for c in inputs:
                ws.cell(r, c).value = None
                ws.cell(r, c).hyperlink = None
        for offset, row in enumerate(rows):
            r = _LOCATION_START_ROW + offset
            for c, value in zip(inputs, (row.place, row.type, row.region, row.district, row.volost, row.link),
                                strict=True):
                if value:
                    _put(ws, r, c, value)
            ws.cell(r, 7, full_location_formula(r))
            for c, formula in ((6, f'=CONCATENATE(B{r}," ",A{r})'), (9, f"=RIGHT(H{r},36)")):
                if ws.cell(r, c).value is None:         # the template's own formula of the row stays
                    ws.cell(r, c, formula)
            if r > last:
                _apply_row_styles(ws, r, offset, styles)
        end = _LOCATION_START_ROW + len(rows) - 1
        for table in ws.tables.values():
            first, _, corner = table.ref.partition(":")
            found = re.fullmatch(r"([A-Z]+)(\d+)", corner)
            if found and int(found[2]) < end:
                table.ref = f"{first}:{found[1]}{end}"

    @staticmethod
    def _write_about(wb: Workbook, roll: Roll, about: RollAbout) -> None:
        from openpyxl.worksheet.hyperlink import Hyperlink

        ws = wb[load_roll_layout().about.title]
        values: dict[tuple[int, int], str] = {
            (4, _ABOUT_COLUMN): about.spravochnik_name, (5, _ABOUT_COLUMN): about.description,
            (6, _ABOUT_COLUMN): str(roll.year), (7, _ABOUT_COLUMN): about.author,
            (8, _ABOUT_COLUMN): about.author_familio_url, (9, _ABOUT_COLUMN): about.author_telegram,
            (17, _CASE_COLUMN): roll.archive, (18, _CASE_COLUMN): roll.fund, (19, _CASE_COLUMN): roll.inventory,
            (20, _CASE_COLUMN): roll.case, (21, _CASE_COLUMN): about.book_name, (22, _CASE_COLUMN): about.settlement,
            (23, _CASE_COLUMN): about.estate, (24, _CASE_COLUMN): about.landlord}
        for (r, c), value in values.items():
            cell = ws.cell(r, c)
            cell.value = None                   # the template's sample is its author's, not ours
            cell.hyperlink = None
            if not value:
                continue
            _put(ws, r, c, _coerce(value) if 18 <= r <= 20 else value)
            target = _own_link(str(ws.cell(r, 1).value or "").strip(), value)
            if target:
                cell.hyperlink = Hyperlink(ref=cell.coordinate, target=target)
