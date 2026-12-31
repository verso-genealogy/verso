"""The household page's suggestions: whose a row is, a brother's patronymic, an age off the revision gap, the roll's own
number.

The review page draws a roll's household as a table and, as the reader types, offers what the roll's own
conventions imply (`ui-v1`'s rules `ref_hint`, `patronymic_hint`, `age_gap`, `number_series`; the parameters stand in
the schema, which is their single source). These are the library's answers; the App mirrors them in JS and a golden file holds the two
equal. A hint is a suggestion: nothing here writes into a record, and a figure the roll states is never replaced.

A household is read as the records JSON writes it: `members` is the household node's `persons` — each a persona
whose `link.written` holds the member's own columns and whose `written` the person's (`given`, `patronymic`, `surname`,
each `{"original": …}`). Which column is which the rule says: every field a function reads is a parameter naming its
item path (`role`, `number`, `ref`, `age`, … — `departure.year` walks into the group), as the page reads them, so the
two read the same columns. A role is the code the schema's rule names (`son`, `wife`). `index` is 0-based into
`members`.

`age_gap` reads the pair as CAI002 does (`census_age.link_ages`, the one place that says which members it skips),
so the page and the linter cannot disagree.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from verso.ru.linters.checks.census_age import CAI002_TOLERANCE, json_age_years, link_ages

__all__ = ["AgeGap", "age_gap", "patronymic_hint", "ref_hint", "series_gap", "series_hint"]

type Member = Mapping[str, Any]



@dataclass(frozen=True)
class AgeGap:
    """A member's ages a revision apart off the expected gap: `expected` the years the book's year implies,
    `found` the years between his two columns."""
    expected: int
    found: int


def _link(member: Member) -> Mapping[str, Any]:
    link = member.get("link", {}).get("written", {})
    return link if isinstance(link, Mapping) else {}


def _at(node: object, path: str) -> object:
    """The value at a dotted `path` of `node`, or None."""
    for key in path.split("."):
        if not isinstance(node, Mapping):
            return None
        node = node.get(key)
    return node


def _field(member: Member, path: str) -> object:
    """The member's item field at `path` (`role`, `departure.year`)."""
    return _at(_link(member), path)


def _whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def ref_hint(members: Sequence[Member], index: int, *, path: str, children: Collection[str],
             parents: Collection[str], spouse: str, min_gap: int, min_husband_age: int, max_wife_older: int,
             spouse_above: bool, role: str, number: str, age: str) -> int | None:
    """The number of the man whose the row `index` is, where the roll leaves it unwritten (`path`, the field it fills).

    A child (a role of `children`) is the nearest man above (a role of `parents`) who has a wife in the household
    and is at least `min_gap` years older. With `spouse_above` his wife too stands above the child: a confession
    list writes a man's children after his wife, so a child between the two is another's, and the search goes on up. A
    roll that lays its men first writes a grandson above his mother too: such a child is offered nobody there, as the
    order cannot tell him from the head's own. A wife (`spouse`) is the nearest of them without one who is at least
    `min_husband_age` and not more than `max_wife_older` years younger than she is. Both ages written, or no hint. The
    head is never offered; nothing is offered where `path` is already written or the man has no number. `role`,
    `number` and `age` are the item fields a member's role, number and age are read from."""
    def number_of(man: Member) -> int | None:
        return _whole(_field(man, number))

    def age_of(member: Member) -> int | None:
        return json_age_years(_field(member, age))

    def married(man: Member, among: Sequence[Member]) -> bool:
        own = number_of(man)
        return own is not None and any(_field(m, role) == spouse and _field(m, path) == own for m in among)

    row = members[index]
    if _field(row, path) is not None:
        return None
    years = age_of(row)
    if years is None:
        return None
    if _field(row, role) in children:
        wives = members[:index] if spouse_above else members

        def fits(man: Member, older: int) -> bool:
            return married(man, wives) and older - years >= min_gap
    elif _field(row, role) == spouse:
        def fits(man: Member, older: int) -> bool:
            return not married(man, members) and older >= min_husband_age and years - older <= max_wife_older
    else:
        return None
    for man in reversed(members[:index]):
        older = age_of(man)
        if _field(man, role) in parents and older is not None and fits(man, older):
            return number_of(man)
    return None


def _patronymic(member: Member, path: str) -> str | None:
    """The written value of the item's person's field `path` (`person.patronymic.original`): its first step is the
    item's person, the rest the person's own path."""
    _person, _, rest = path.partition(".")
    value = _at(member.get("written", {}), rest)
    return value if isinstance(value, str) and value else None


def patronymic_hint(members: Sequence[Member], index: int, *, path: str, of_role: str, from_role: str, role: str,
                    number: str, ref: str) -> str | None:
    """A member of `of_role` (a brother) written with no patronymic (`path`) takes the written one of the member he is
    written under — the one his `ref` names, the member of `from_role` (the head) where it names none. `role`,
    `number` and `ref` are the item fields a member's role, number and reference are read from."""
    row = members[index]
    if _field(row, role) != of_role or _patronymic(row, path) is not None:
        return None
    under = _whole(_field(row, ref))
    if under is None and _field(row, ref) is not None:
        return None
    whose = next((m for m in members if m is not row and (
        _field(m, role) == from_role if under is None else _whole(_field(m, number)) == under)), None)
    return _patronymic(whose, path) if whose is not None else None


def age_gap(member: Member, book_year: int, *, gaps: Mapping[str, int], age: str, previous: str, departure_year: str,
            departure_reason: str, hidden: str, comment: str, previous_year: int | None = None) -> AgeGap | None:
    """The member's two ages, where they are off the revision gap by more than a year (CAI002's finding); else None.

    `gaps` is the schema's table: a book's year → the year of the revision its previous-age column counts from;
    `previous_year` the year the book itself writes, which goes before it (`census_age.previous_year_of`). The other
    parameters are the item fields CAI002 reads — the two ages, the departure's two fields, the hidden mark, the
    comment its «прошлая РС» marker stands in."""
    if previous_year is None or previous_year >= book_year:
        previous_year = gaps.get(str(book_year))
    if previous_year is None:
        return None
    # The pair is read under the factory's names, which `link_ages` takes; a field not written is not there.
    read = {"age": age, "previous_age": previous, "departure_year": departure_year,
            "departure_reason": departure_reason, "hidden": hidden, "comment": comment}
    link = {name: value for name, at in read.items() if (value := _field(member, at)) is not None}
    pair = link_ages(link)
    if pair is None:
        return None
    expected = book_year - previous_year
    found = pair.age - pair.previous
    return None if abs(found - expected) <= CAI002_TOLERANCE else AgeGap(expected, found)


def _expected(members: Sequence[Member], sexes: Sequence[str | None], index: int, *, path: str,
              hidden: str) -> int | None:
    """The number the row `index` holds if its sex's count runs on from the last written one above it, each row of that
    sex left unwritten on the way taking one. None where nothing above is written, and where a row whose sex is not
    known stands between: it may be one of the count."""
    row = members[index]
    if sexes[index] is None or _field(row, hidden) is True:
        return None
    steps = 1
    for i in range(index - 1, -1, -1):
        if _field(members[i], hidden) is True:
            continue
        if sexes[i] is None:
            return None
        if sexes[i] != sexes[index]:
            continue
        written = _field(members[i], path)
        if written is None:
            steps += 1
            continue
        number = _whole(written)
        return None if number is None else number + steps
    return None


def series_hint(members: Sequence[Member], sexes: Sequence[str | None], index: int, *, path: str,
                hidden: str) -> int | None:
    """The scribe's number of the row `index` where it is not written (`path`): the next of its sex.

    An исповедная роспись counts men and women apart, each straight through the roll. `sexes` are the members' (`male`,
    `female`), None where not known — by the role, else as the reader of the names has it: the records JSON states no sex
    of a head. Nothing is offered to a member the roll does not name (`hidden`)."""
    if _field(members[index], path) is not None:
        return None
    return _expected(members, sexes, index, path=path, hidden=hidden)


def series_gap(members: Sequence[Member], sexes: Sequence[str | None], index: int, *, path: str,
               hidden: str) -> int | None:
    """The number expected of the row `index` where the one written does not follow its sex's count; else None. A gap is
    a line left out as often as the scribe's own slip: a mark for the reader, no finding."""
    number = _whole(_field(members[index], path))
    if number is None:
        return None
    expected = _expected(members, sexes, index, path=path, hidden=hidden)
    return None if expected == number else expected
