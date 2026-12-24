"""A persona as a GEDCOM individual: its two names, its sex and its id (the events are the projection's).

- The **modern** form is the persona's `NameClaim`s of basis `Stated`. A piece some claim restates as `Derived`
  (a newborn's patronymic from the father, a surname the DSL inherited — `last_name_in_book=False`) is in neither
  name: the record did not write it. A persona with no `Stated` claim at all (a roll's reconstructed member, whom
  the book does not name) is named by its derived claims — or it would be no name at all.
- The **written** form is what the call wrote: the person node's `written` keys (`given.original`,
  `patronymic.original`, `surname.original`), never the built `Person`, whose `patr_orig` a roll may have
  overwritten. A surname written with `surname.in_book: false` was not in the book.
- The patronymic by `GedcomOptions.patronymic_as`: `both` — the second word of GIVN and the `_PATR` tag; `givn` —
  GIVN alone; `tag` — the tag alone.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from verso.core.targets.gedcom import Citation, ExternalId, Individual, Name
from verso.ru.facts.model import Derived, NameClaim, Persona, Stated
from verso.ru.gedcom import vocabulary
from verso.ru.gedcom.options import GedcomOptions
from verso.ru.gender import Gender

#: The `TYPE` of a persona's `EXID` (7) and `REFN` (5.5.1): its records-JSON id, rule r1.
ID_TYPE = "https://github.com/verso-genealogy/verso/blob/main/docs/records-json.md#ids"

_PIECES = ("given", "patronymic", "surname", "birth_surname")


@dataclass(frozen=True)
class _Pieces:
    given: str = ""
    patronymic: str = ""
    surname: str = ""
    birth_surname: str = ""


def individual_of(persona: Persona, claims: Sequence[NameClaim], node: Mapping[str, Any] | None,
                  options: GedcomOptions, *, citations: tuple[Citation, ...] = ()) -> Individual:
    """`persona`'s individual from its believed `NameClaim`s and its person node: names, sex, its r1 id."""
    modern = _name(_modern(claims), options)
    written = _name(_written(node), options)
    if options.names == "modern":
        names = (modern, _other(written, "name.written"))
    else:
        names = (written, _other(modern, "name.modern"))
    return Individual(key=persona.id, names=names, sex=_sex(claims), citations=citations,
                      ids=(ExternalId(persona.id, ID_TYPE),))


def _modern(claims: Sequence[NameClaim]) -> _Pieces:
    stated = [c for c in claims if isinstance(c.basis, Stated)]
    derived = [c for c in claims if isinstance(c.basis, Derived)]
    if not stated:  # nothing of the name is the book's: the author's reconstruction names them
        stated, derived = derived, []
    pieces: dict[str, str] = {}
    for piece in _PIECES:
        if any(getattr(c, piece) for c in derived):
            continue
        pieces[piece] = next((str(getattr(c, piece)) for c in stated if getattr(c, piece)), "")
    return _Pieces(**pieces)


def _written(node: Mapping[str, Any] | None) -> _Pieces:
    written: Mapping[str, Any] = (node or {}).get("written") or {}

    def original(key: str) -> str:
        group = written.get(key)
        return str(group.get("original") or "") if isinstance(group, Mapping) else ""

    surname_group = written.get("surname")
    in_book = not (isinstance(surname_group, Mapping) and surname_group.get("in_book") is False)
    return _Pieces(given=original("given"), patronymic=original("patronymic"),
                   surname=original("surname") if in_book else "")


def _name(p: _Pieces, options: GedcomOptions) -> Name:
    in_given = options.patronymic_as in ("both", "givn")
    given = " ".join(w for w in (p.given, p.patronymic if in_given else "") if w)
    return Name(given=given, surname=p.surname,
                patronymic=p.patronymic if options.patronymic_tag else "",
                birth_surname=p.birth_surname)


def _other(name: Name, phrase: str) -> Name:
    return Name(given=name.given, surname=name.surname, patronymic=name.patronymic,
                birth_surname=name.birth_surname, primary=False, phrase=vocabulary.word(phrase))


def _sex(claims: Sequence[NameClaim]) -> Literal["M", "F", "U"]:
    gender = next((c.gender for c in claims if c.gender is not None), None)
    if gender == Gender.MALE:
        return "M"
    if gender == Gender.FEMALE:
        return "F"
    return "U"
