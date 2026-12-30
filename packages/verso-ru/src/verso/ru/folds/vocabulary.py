"""What a fold says of a person beyond its mentions: the vocabulary of `persons/*.py` (table A1, signed 08.12.2026).

Four modes, each a keyword of `person(…)`:

- `name=Name(…)` — the name forms the person goes by (pin; Geni's `preference`);
- `reject=[Reject(…), …]` — values that are not this person's: a name form, an event's date (Geni's `ignore`);
- `known=[Known(…), …]` — researched facts merged as one more record would be (Geni's `additional_info`);
- `fixed=[…]` — facts that stand above the records, replacing what they give (Geni's `override`).

`Known(…)` and `Reject(…)` are groups: each is one item of today's `additional_info` and `ignore`, in order. A
group's facts merge together (a married surname with the maiden one), and its checks report it whole.

The facts: `Name(given, patronymic, surname, maiden, aliases)`; the events `Birth`, `Baptism`, `Death`, `Burial`,
each `(date, place)` — `Death(after=1894)` and `Birth(before=…)` are a `Date` with its range —; `Residence(place)`,
`Occupation(text)`, `CauseOfDeath(text)`, `Sex(gender)`. A place is a corpus place by its name (`places.toml`).

Beside the modes stands `accepted=[Accepted("born", "r1:…", "r1:…", why="…"), …]`: the person's records are known to
disagree in that point, and it is one person all the same. It is no fact of the person, so no target reads it: it is an
answer to the check that finds the disagreement, which hears it (`verso.ru.facts.known`). The point is a check's code
(`CHECKS`), the ids the mentions it was found on, `why` the reason, where one was given.

`READERS` says which target reads each (mode, field) pair: a fact no enabled target reads is a load error (D3), so a
value cannot sit in a fold doing nothing — `fixed=[Sex(…)]` today, which no target reads.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields
from enum import StrEnum

from verso.core import places
from verso.core.folds.load import site
from verso.core.folds.model import FoldError
from verso.ru.gender import Gender
from verso.ru.messages import t


class Mode(StrEnum):
    NAME = "name"
    REJECT = "reject"
    KNOWN = "known"
    FIXED = "fixed"


def _refuse(message: object) -> FoldError:
    return FoldError(site(), message)


@dataclass(frozen=True, slots=True)
class Date:
    """A date as the Geni models hold one (`GeniDate`), field for field: `range` is its `date_range`
    (`"after"`, `"before"`, `"between"`), `end_*` the second date of a `between`."""
    year: int | None = None
    month: int | None = None
    day: int | None = None
    circa: bool = False
    range: str | None = None
    end_year: int | None = None
    end_month: int | None = None
    end_day: int | None = None
    end_circa: bool = False

    def __post_init__(self) -> None:
        if self.range not in (None, "after", "before", "between"):
            raise _refuse(t("folds.vocabulary.range", range=repr(self.range)))
        for name in ("year", "month", "day", "end_year", "end_month", "end_day"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool)):
                raise _refuse(t("folds.vocabulary.not_a_number", field=name, value=repr(value)))


def _place(value: str | None) -> str | None:
    if value is not None and value not in places.current().bodies:
        raise _refuse(t("folds.vocabulary.place", place=value))
    return value


def _event_date(date: Date | None, after: int | None, before: int | None) -> Date | None:
    given = [d for d in (date, after, before) if d is not None]
    if len(given) > 1:
        raise _refuse(t("folds.vocabulary.one_date"))
    if after is not None:
        return Date(after, range="after")
    if before is not None:
        return Date(before, range="before")
    return date


@dataclass(frozen=True, slots=True, init=False)
class _Event:
    """An event: its date and place, each optional; `after=`/`before=` a year as a `Date` with its range."""
    date: Date | None
    place: str | None

    def __init__(self, date: Date | None = None, place: str | None = None, *, after: int | None = None,
                 before: int | None = None) -> None:
        if date is not None and not isinstance(date, Date):  # pyright: ignore[reportUnnecessaryIsInstance] — as written
            raise _refuse(t("folds.vocabulary.date", value=repr(date)))
        object.__setattr__(self, "date", _event_date(date, after, before))
        object.__setattr__(self, "place", _place(place))
        if self.date is None and self.place is None:
            raise _refuse(t("folds.vocabulary.empty", fact=type(self).__name__))


class Birth(_Event):
    __slots__ = ()


class Baptism(_Event):
    __slots__ = ()


class Death(_Event):
    __slots__ = ()


class Burial(_Event):
    __slots__ = ()


def _names(value: object) -> bool:
    """A list of names as a DSL file wrote it: not a string, every item a non-empty string."""
    if isinstance(value, str) or not isinstance(value, list | tuple):
        return False
    items: list[object] = list(value)  # pyright: ignore[reportUnknownArgumentType] — checked item by item
    return all(isinstance(a, str) and a for a in items)


@dataclass(frozen=True, slots=True)
class Name:
    """A person's name forms; `aliases` the other forms they go by (Geni's nicknames)."""
    given: str | None = None
    patronymic: str | None = None
    surname: str | None = None
    maiden: str | None = None
    aliases: Sequence[str] = ()             # kept as a tuple

    def __post_init__(self) -> None:
        if not _names(self.aliases):
            raise _refuse(t("folds.vocabulary.aliases", value=repr(self.aliases)))
        object.__setattr__(self, "aliases", tuple(self.aliases))
        if not any((self.given, self.patronymic, self.surname, self.maiden, self.aliases)):
            raise _refuse(t("folds.vocabulary.empty", fact="Name"))


@dataclass(frozen=True, slots=True)
class Residence:
    place: str

    def __post_init__(self) -> None:
        _place(self.place)


@dataclass(frozen=True, slots=True)
class Occupation:
    text: str


@dataclass(frozen=True, slots=True)
class CauseOfDeath:
    text: str


@dataclass(frozen=True, slots=True)
class Sex:
    gender: Gender


Event = Birth | Baptism | Death | Burial
Fact = Name | Birth | Baptism | Death | Burial | Residence | Occupation | CauseOfDeath | Sex
FACTS: tuple[type, ...] = (Name, Birth, Baptism, Death, Burial, Residence, Occupation, CauseOfDeath, Sex)
EVENTS: tuple[type, ...] = (Birth, Baptism, Death, Burial)


def _check_facts(facts: Sequence[object], where: str) -> tuple[Fact, ...]:
    for fact in facts:
        if not isinstance(fact, FACTS):
            raise _refuse(t("folds.vocabulary.not_a_fact", where=where, value=repr(fact)))
    return tuple(facts)  # pyright: ignore[reportReturnType] — checked above


@dataclass(frozen=True, slots=True, init=False)
class Known:
    """One researched item: its facts merge together, as one record would."""
    facts: tuple[Fact, ...]

    def __init__(self, *facts: Fact) -> None:
        if not facts:
            raise _refuse(t("folds.vocabulary.empty", fact="Known"))
        object.__setattr__(self, "facts", _check_facts(facts, "Known"))


@dataclass(frozen=True, slots=True, init=False)
class Reject:
    """One rejected item: name forms and events' dates that are not this person's."""
    facts: tuple[Name | Event, ...]

    def __init__(self, *facts: Name | Event) -> None:
        if not facts:
            raise _refuse(t("folds.vocabulary.empty", fact="Reject"))
        object.__setattr__(self, "facts", _check_facts(facts, "Reject"))


# What two records of one person may disagree in, by the code of the check that finds it: the father, a second birth, a
# second death, a death before a sign of life, a birth before the parents' marriage, one too long after the father's
# death, a christening day against the birth year an age gives.
CHECKS: tuple[str, ...] = ("father", "born", "died", "order", "premarital", "posthumous", "birth_day")


@dataclass(frozen=True, slots=True, init=False)
class Accepted:
    """A disagreement of a person's records that is known and leaves them one person: the check's code, the ids of the
    mentions it was found on, and why the records disagree, in a line of words."""
    check: str
    mentions: tuple[str, ...]
    why: str | None = None

    def __init__(self, check: str, *mentions: str, why: str | None = None) -> None:
        if check not in CHECKS:
            raise _refuse(t("folds.vocabulary.check", check=repr(check), checks=", ".join(CHECKS)))
        if not mentions or not all(isinstance(m, str) and m for m in mentions):  # pyright: ignore[reportUnnecessaryIsInstance] — as written
            raise _refuse(t("folds.vocabulary.accepted_mentions", value=repr(mentions)))
        if why is not None and not (isinstance(why, str) and why.strip() and why.isprintable()):  # pyright: ignore[reportUnnecessaryIsInstance] — as written
            raise _refuse(t("folds.vocabulary.accepted_why", value=repr(why)))
        object.__setattr__(self, "check", check)
        object.__setattr__(self, "mentions", tuple(mentions))
        object.__setattr__(self, "why", why)


# --- what a fact sets: (fact, field) pairs, in a fixed order

_NAME_FIELDS = ("given", "patronymic", "surname", "maiden", "aliases")


def set_fields(fact: Fact) -> Iterator[str]:
    """The fields a fact sets, as `Fact.field` (`Name.given`, `Death.date`, `Residence`)."""
    kind = type(fact).__name__
    if isinstance(fact, Name):
        yield from (f"Name.{f}" for f in _NAME_FIELDS if getattr(fact, f))
    elif isinstance(fact, _Event):
        yield from (f"{kind}.{f.name}" for f in fields(fact) if getattr(fact, f.name) is not None)
    else:
        yield kind


# Which target reads each (mode, field) pair — the Geni translator's reading of preference, ignore,
# additional_info and override (table A1). Familio reads the translator's canonicals, so Geni's reading is its.
_NAMES = frozenset(f"Name.{f}" for f in _NAME_FIELDS)
_EVENTS = frozenset(f"{e}.{f}" for e in ("Birth", "Baptism", "Death", "Burial") for f in ("date", "place"))
_EVENT_DATES = frozenset(f"{e}.date" for e in ("Birth", "Baptism", "Death", "Burial"))
READERS: Mapping[str, Mapping[Mode, frozenset[str]]] = {
    "geni": {
        Mode.NAME: _NAMES,
        Mode.REJECT: frozenset(_NAMES - {"Name.aliases"}) | _EVENT_DATES,
        Mode.KNOWN: _NAMES | _EVENTS | {"Residence", "Occupation", "CauseOfDeath"},
        Mode.FIXED: _NAMES | _EVENTS | {"Residence", "Occupation"},
    },
}


def read_by(mode: Mode, name: str, targets: Mapping[str, Mapping[Mode, frozenset[str]]] = READERS) -> bool:
    return any(name in table.get(mode, frozenset()) for table in targets.values())


@dataclass(frozen=True, slots=True)
class Options:
    """What `person(…)` says of a person beyond its mentions: its four modes and the disagreements accepted, as
    written."""
    name: Name | None = None
    reject: tuple[Reject, ...] = ()
    known: tuple[Known, ...] = ()
    fixed: tuple[Fact, ...] = field(default=())
    accepted: tuple[Accepted, ...] = ()

    def facts(self) -> Iterator[tuple[Mode, Fact]]:
        if self.name is not None:
            yield Mode.NAME, self.name
        for group in self.reject:
            for fact in group.facts:
                yield Mode.REJECT, fact
        for known in self.known:
            for fact in known.facts:
                yield Mode.KNOWN, fact
        for fact in self.fixed:
            yield Mode.FIXED, fact


def options(name: object = None, reject: Sequence[object] = (), known: Sequence[object] = (),
            fixed: Sequence[object] = (), accepted: Sequence[object] = ()) -> Options:
    """The options of a `person(…)` call, checked: each mode its own kind of value, every fact read by a target,
    a field written once in one group (a `Known`, a `Reject`, the `fixed` list)."""
    if name is not None and not isinstance(name, Name):
        raise _refuse(t("folds.vocabulary.mode", mode="name", expected="Name(…)", value=repr(name)))
    for mode, values, cls in (("reject", reject, Reject), ("known", known, Known), ("accepted", accepted, Accepted)):
        if isinstance(values, str | bytes) or not all(isinstance(v, cls) for v in values):
            raise _refuse(t("folds.vocabulary.mode", mode=mode, expected=f"[{cls.__name__}(…), …]", value=repr(values)))
    if isinstance(fixed, str | bytes):
        raise _refuse(t("folds.vocabulary.mode", mode="fixed", expected="[…]", value=repr(fixed)))
    _check_facts(list(fixed), "fixed")
    built = Options(name, tuple(reject), tuple(known), tuple(fixed), tuple(accepted))  # pyright: ignore[reportArgumentType]
    groups: list[tuple[str, Sequence[Fact]]] = [("fixed", built.fixed)]
    groups += [("known", k.facts) for k in built.known] + [("reject", r.facts) for r in built.reject]
    for where, facts in groups:
        seen: set[str] = set()
        for fact in facts:
            for name_ in set_fields(fact):
                if name_ in seen:
                    raise _refuse(t("folds.vocabulary.twice", field=name_, where=where))
                seen.add(name_)
    for mode, fact in built.facts():
        for name_ in set_fields(fact):
            if not read_by(mode, name_):
                raise _refuse(t("folds.vocabulary.unread", mode=mode.value, field=name_))
    return built
