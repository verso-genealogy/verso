"""The dates a civil marriage act names, as a reading wrote them in comments before the DSL had fields for them —
the one reader `verso fix-civil-dates` (the codemod that lifts them) asks, and the one writer the CSVs say the
fields in: in the record's comment, in the forms' words, the births by role («жених р. 4.07.1897»). A lifted file's
comment column says what it said, not byte for byte: the dates stand after the rest of the comment, written as the
forms write them (the wedding's day padded, a birth's not).

A `comment=` is fragments apart by «;». The fixed forms:

- `late` — on the record, «поздняя регистрация: брак DD.MM.YYYY»: the act registers a wedding of that day, the
  record's own date being the registration → `marriage(marriage_date=)`;
- `born` — on a spouse's `person()`, «р. D.MM.YYYY»: the birth the act writes of the spouse →
  `marriage(groom_birth_date=)` / `bride_birth_date=`;
- `role_born` — on the record, «жених р. D.MM.YYYY», «невеста р. D.MM.YYYY»: the same, said of a role.

A date is what `read_written_date` reads — «4.07.1907», «04.07.1907», «4 июля 1907», «июль 1907», «1907», each with
«г.» or without — and nothing else: a fragment whose date it does not read («1907?», «р. 1899 (1899 №74)») is no
form and stays. One more shape is recognised and never lifted: `dated_by_wedding` — «поздняя регистрация: рег.
DD.MM.YYYY, брак DD.MM.YYYY», a record dated by its WEDDING with the registration in the comment. Lifting it means
moving the record to the set of its registration's year (another file, another id), which is the author's.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from verso.ru.domain.event_date import EventDate, read_written_date, written_date

#: The forms, by the name the codemod counts them under.
LATE, BORN, ROLE_BORN, DATED_BY_WEDDING = "late", "born", "role_born", "dated_by_wedding"
FORMS = (LATE, BORN, ROLE_BORN)

SEPARATOR = "; "
GROOM, BRIDE = "groom", "bride"
ROLES = (GROOM, BRIDE)
#: The field of the marriage each reading fills.
MARRIAGE_DATE = "marriage_date"
BIRTH_FIELDS = {GROOM: "groom_birth_date", BRIDE: "bride_birth_date"}

_LATE = re.compile(r"^поздняя\s+регистрация\s*:\s*брак\s+(?P<date>.+?)\s*\.?$", re.IGNORECASE)  # i18n: content — the reading's fixed form
_DATED_BY_WEDDING = re.compile(r"^поздняя\s+регистрация\s*:\s*рег\.", re.IGNORECASE)  # i18n: content — the older form
_BORN = re.compile(r"^р\.\s*(?P<date>.+?)\s*\.?$")  # i18n: content — «р.», born
_ROLE_BORN = re.compile(r"^(?P<role>жених|невеста)\s+р\.\s*(?P<date>.+?)\s*\.?$", re.IGNORECASE)  # i18n: content — the roles
_ROLE_WORDS = {"жених": GROOM, "невеста": BRIDE}  # i18n: content — the roles
_SEPARATED = re.compile(r"(;\s*)")


@dataclass(frozen=True)
class Lifted:
    """What a comment's fragments say of the fields, and the comment left once they are lifted (None: nothing
    left). `dates` — the field's name → its date; `forms` — the form of each fragment lifted."""
    dates: dict[str, EventDate]
    comment: str | None
    forms: tuple[str, ...]
    dated_by_wedding: bool = False


def _date(text: str) -> EventDate | None:
    date = read_written_date(text)
    return date if date is not None and date.year is not None else None


def _pieces(comment: str) -> list[str]:
    """The comment as fragments and the separators between them, alternately (fragments at even places), so a
    comment rebuilt from them is the comment."""
    return _SEPARATED.split(comment)


def _without(pieces: list[str], dropped: set[int]) -> str | None:
    """The comment with the fragments at `dropped` gone, each with the separator before it — after it, for the
    first — every other byte as written; None where nothing but blanks is left."""
    keep = list(pieces)
    for k in sorted(dropped, reverse=True):
        if k > 0:
            del keep[k - 1:k + 1]
        else:
            del keep[0:2]
    rest = "".join(keep)
    return rest if rest.strip() else None


def read_record_comment(comment: str | None, empty: tuple[str, ...]) -> Lifted | None:
    """The fields a marriage's own `comment=` fills — of `empty`, the fields not yet written (`marriage_date`,
    `groom_birth_date`, `bride_birth_date`) — or None where it fills none and holds no `dated_by_wedding` form.
    A form whose field is written, or said twice, stays in the comment."""
    if not comment:
        return None
    pieces = _pieces(comment)
    dates: dict[str, EventDate] = {}
    dropped: set[int] = set()
    forms: list[str] = []
    dated_by_wedding = False
    for k in range(0, len(pieces), 2):
        part = pieces[k].strip()
        field = date = None
        form = ""
        if (m := _LATE.match(part)) is not None:
            field, date, form = MARRIAGE_DATE, _date(m["date"]), LATE
        elif (m := _ROLE_BORN.match(part)) is not None:
            field, date, form = BIRTH_FIELDS[_ROLE_WORDS[m["role"].lower()]], _date(m["date"]), ROLE_BORN
        elif _DATED_BY_WEDDING.match(part):
            dated_by_wedding = True
        if field is not None and date is not None and field in empty and field not in dates:
            dates[field] = date
            dropped.add(k)
            forms.append(form)
    if not dates and not dated_by_wedding:
        return None
    return Lifted(dates, _without(pieces, dropped) if dates else comment, tuple(forms), dated_by_wedding)


def read_person_comment(comment: str | None) -> Lifted | None:
    """The birth a spouse's `person(comment=)` writes in the fixed form «р. D.MM.YYYY», the fragment lifted; None
    where there is none (or two: which is the act's is the author's)."""
    if not comment:
        return None
    pieces = _pieces(comment)
    found = [(k, date) for k in range(0, len(pieces), 2)
             if (m := _BORN.match(pieces[k].strip())) is not None and (date := _date(m["date"])) is not None]
    if len(found) != 1:
        return None
    k, date = found[0]
    return Lifted({"birth": date}, _without(pieces, {k}), (BORN,))


# ------------------------------------------------------------------ the CSV's words

def _point(date: EventDate, *, pad_day: bool) -> str | None:
    """«03.02.1919» / «3.02.1919», «02.1919», «1919» — a point as the fixed forms write it; None for any other."""
    if date.has_range or date.date_range is not None or date.circa or date.year is None:
        return None
    if date.month is None:
        return str(date.year)
    if date.day is None:
        return f"{int(date.month):02d}.{date.year}"
    return f"{date.day:02d}.{int(date.month):02d}.{date.year}" if pad_day else f"{date.day}.{int(date.month):02d}.{date.year}"


def late_text(date: EventDate | None) -> str:
    """`marriage_date=` as the record's comment said it: «поздняя регистрация: брак 03.02.1919»; "" without one."""
    if date is None or date.year is None:
        return ""
    return f"поздняя регистрация: брак {_point(date, pad_day=True) or written_date(date)}"  # i18n: content — the fixed form


def born_text(date: EventDate | None) -> str:
    """A spouse's birth as the person's comment said it: «р. 4.07.1907»; "" without one."""
    if date is None or date.year is None:
        return ""
    return f"р. {_point(date, pad_day=False) or written_date(date)}"  # i18n: content — the fixed form


_ROLE_SAID = {GROOM: "жених", BRIDE: "невеста"}  # i18n: content — the roles


def with_fragment(comment: str | None, fragment: str) -> str:
    """`comment` with `fragment` after it, «; » between: what a CSV writes where the reading wrote both."""
    return SEPARATOR.join(part for part in (comment, fragment) if part)


def said_in_comment(record: object) -> str:
    """A civil marriage's `comment=` with the dates its fields hold said after it — «…; поздняя регистрация: брак
    03.02.1919; жених р. 4.07.1897» — what a CSV, which has no column for them, writes; the comment alone, or "",
    where the act holds none."""
    parts = [getattr(record, "comment", None) or "", late_text(getattr(record, MARRIAGE_DATE, None))]
    for role in ROLES:
        if said := born_text(getattr(record, BIRTH_FIELDS[role], None)):
            parts.append(f"{_ROLE_SAID[role]} {said}")
    return SEPARATOR.join(part for part in parts if part)
