"""A finding's param that is an id — a role, a slot, a record's verb, as the DSL names them — and reads in the
interface's language: `Said`.

A param holds what the DSL wrote or a code, never a word of a language (`issue`); the JSON of `dsllint --json`
and the baseline's key are made of it. Where the text says that id as a word («статус сына», «a son's»), the id
stays the param and the word is the catalog's: a `Said` is the id as a `str` — what the JSON, the baseline and
any comparison read, unchanged — whose text in a message is its `message`, rendered in the language of the
moment. So a Russian text says «сын» where it printed `son`, and the finding keeps its key.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Self

from verso.core.i18n import Message
from verso.ru.dsl.records.census import CensusRole
from verso.ru.messages import PACKAGE, form, t


class Said(str):
    """`value` (the id: the param as the JSON and the baseline keep it) that a message says as `message`."""
    message: Message

    def __new__(cls, value: str, message: Message) -> Self:
        out = super().__new__(cls, value)
        out.message = message
        return out

    def __format__(self, spec: str) -> str:
        return format(str(self.message), spec)

    def __reduce__(self) -> tuple[type[Said], tuple[str, Message]]:
        return type(self), (str(self), self.message)


#: The roles `forms.role.<id>` names, in both catalogs.
ROLES = frozenset({
    "father", "mother", "husband", "wife", "son", "daughter", "brother", "sister", "child", "newborn_male",
    "newborn_female", "deceased_male", "deceased_female", "groom", "bride", "godfather", "godmother", "surety",
    "witness", "relative", "relative_female", "household_member"})


def role(id_: str, case: str = "nom", *, word: str | None = None) -> str:
    """A role of a vital record (`father`, `son`, `relative`: `forms.role.<id>`) in `case`; `word` the form's id
    where it is not the role's (`deceased` said as `deceased_female`). A role the catalog has no form of stays
    as written."""
    return Said(id_, form("role", word or id_, case)) if (word or id_) in ROLES else id_


def expected(id_: str, gender: str) -> str:
    """The role `id_` of a vital record's slot (`groom`, `child`, `deceased`, `relative`) in the genitive, for a
    person expected to be of `gender` (`MALE`, `FEMALE`): «для умершей ожидается FEMALE»."""
    return role(id_, "gen", word=_gendered(id_, female=gender == "FEMALE"))


def _gendered(id_: str, *, female: bool) -> str | None:
    """The form's id of a role whose word has a sex of its own: the deceased, a relative."""
    if id_ == "deceased":
        return "deceased_female" if female else "deceased_male"
    if id_ == "relative" and female:
        return "relative_female"
    return None


def census_role(value: str) -> str:
    """A roll member's role as the census checks name it — the `CensusRole` member's name in lower case (`son`,
    `daughter_in_law`), `member` or empty for a member with no role — said as the catalog's word for it
    (`ui.enum.census_role.<id>`; none: `forms.role.household_member`). A value no role has stays as written."""
    if value in ("", "member"):
        return Said(value, form("role", "household_member"))
    if value.upper() in CensusRole.__members__:
        return Said(value, Message(PACKAGE, f"ui.enum.census_role.{value.lower()}", {}))
    return value


_NUMBERED = re.compile(r"^(witness|god_parent)(\d+)$")


_FEMALE_DEFAULTS = frozenset({"status_female", "status_mother", "status_bride"})


def slot(kwarg: str, verb: str, field: str, case: str = "gen") -> str:
    """A person slot of a vital record (`groom`, `witness3`, `god_parent2`: `status_redundancy.Slot.kwarg`) in
    `case`, whose status is the book's default `field` (`status_female`): a numbered one is its role and its
    number — a marriage's witness is a surety, a godparent on a woman's default a godmother. A slot no role
    names stays as written."""
    numbered = _NUMBERED.match(kwarg)
    if numbered is None:
        return role(kwarg, case, word=_gendered(kwarg, female=field in _FEMALE_DEFAULTS)) if kwarg in (
            "groom", "bride", "father", "mother", "relative") else kwarg
    name, number = numbered.groups()
    if name == "witness":
        word = "surety" if verb == "marriage" else "witness"
    else:
        word = "godmother" if field in _FEMALE_DEFAULTS else "godfather"
    return Said(kwarg, t("words.numbered", word=form("role", word, case), number=number))


def book(verb: str) -> str:
    """A vital record's verb (`birth`, `marriage`, `death`) as the book of them: «книги рождений»."""
    return Said(verb, form("book", verb, "gen")) if verb in ("birth", "marriage", "death") else verb


_MONTHS = ("JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER",
           "NOVEMBER", "DECEMBER")


def month(name: str, case: str = "nom", *, day: int | None = None, year: int | None = None) -> str:
    """A month as the DSL names it (`Month.MAY.name`), with its day or its year: the id is the text it printed —
    `8 MAY`, `FEBRUARY 1801` — and the word the catalog's (`forms.month.<id>`): «8 мая», «феврале 1801»; the
    case `in`, a month without its day as a time, «в августе»."""
    shown = f"{day} {name}" if day else f"{name} {year}" if year is not None else name
    if name not in _MONTHS:
        return shown
    word = form("month", name.lower(), "gen" if day else "prep" if case == "in" else case)
    if day:
        return Said(shown, t("words.day_month", day=day, month=word))
    if case == "in":
        return Said(shown, t("words.in_month", month=word))
    return Said(shown, t("words.numbered", word=word, number=year) if year is not None else word)


def either(options: Sequence[str]) -> str:
    """«'a' или 'b'»: the options, the last after the language's «or»; the JSON keeps them joined by « or »."""
    if len(options) < 2:
        return "".join(options)
    return Said(" or ".join(options), t("words.either", some=", ".join(options[:-1]), last=options[-1]))
